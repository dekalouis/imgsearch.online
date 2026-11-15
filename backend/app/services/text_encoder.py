"""Local CLIP text encoder — ViT-H/14 text tower only. Load once at startup.

Memory modes (controlled by TEXT_TOWER_R2_KEY env var)
-------------------------------------------------------
TEXT_TOWER_R2_KEY set (optimised path):
    Downloads pre-exported float16 text-tower checkpoint (~700 MB) from R2.
    Peak RAM: ~4.4 GB (open_clip always inits full model in fp32 internally).
    Steady-state: ~1.4 GB (fp16 text tower only, after malloc_trim).
    Run scripts/export_text_tower.py --upload once to populate R2.

TEXT_TOWER_R2_KEY not set (fallback):
    Downloads and loads full pretrained ViT-H/14, then deletes vision encoder.
    Peak RAM: ~7.8 GB.  Steady-state: ~2 GB.
    Set TEXT_TOWER_R2_KEY=models/vit_h14_text_tower.pt on Railway to cut
    peak by ~3.4 GB and steady-state by ~0.6 GB.
"""
import gc
import logging
import os
import threading

import ctypes

import open_clip
import torch

logger = logging.getLogger(__name__)


def _malloc_trim() -> None:
    """Return freed glibc heap pages to the OS (Linux only, no-op elsewhere)."""
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except Exception:
        pass

_model = None
_tokenizer = None
_lock = threading.Lock()
_ready = threading.Event()

# R2 object key for the text-tower checkpoint.
# Set to e.g. "models/vit_h14_text_tower.pt" on Railway to enable the
# optimised memory path. The file is created automatically on first startup.
_TEXT_TOWER_R2_KEY: str = os.environ.get("TEXT_TOWER_R2_KEY", "")
# Local path where the checkpoint is cached across container restarts.
_TEXT_TOWER_CACHE: str = os.environ.get("TEXT_TOWER_CACHE", "/tmp/vit_h14_text_tower.pt")

_PROMPT_TEMPLATES = [
    "{}",
    "a photo of {}",
    "an image showing {}",
    "a picture of {}",
]
_HUMAN_TERMS = frozenset({
    "girl", "girls", "boy", "boys",
    "man", "men", "woman", "women",
    "person", "people", "player", "players",
    "athlete", "athletes", "kid", "kids", "child", "children",
    "team", "crowd",
})
_HUMAN_EXTRA_TEMPLATE = "a photo of a person: {}"


def _r2_client():
    import boto3
    account_id = os.environ.get("R2_ACCOUNT_ID", "")
    endpoint = (
        os.environ.get("R2_ENDPOINT_URL")
        or f"https://{account_id}.r2.cloudflarestorage.com"
    )
    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=os.environ.get("R2_ACCESS_KEY_ID", ""),
        aws_secret_access_key=os.environ.get("R2_SECRET_ACCESS_KEY", ""),
        region_name="auto",
    ), os.environ.get("R2_BUCKET_NAME", "")


def _exists_in_r2() -> bool:
    import botocore.exceptions
    client, bucket = _r2_client()
    try:
        client.head_object(Bucket=bucket, Key=_TEXT_TOWER_R2_KEY)
        return True
    except botocore.exceptions.ClientError as e:
        if e.response["Error"]["Code"] in ("404", "NoSuchKey"):
            return False
        raise


def _download_from_r2() -> None:
    logger.info("Downloading text tower checkpoint from R2 (%s)…", _TEXT_TOWER_R2_KEY)
    tmp = _TEXT_TOWER_CACHE + ".tmp"
    try:
        client, bucket = _r2_client()
        client.download_file(bucket, _TEXT_TOWER_R2_KEY, tmp)
        os.replace(tmp, _TEXT_TOWER_CACHE)  # atomic on Linux — no partial file at cache path
    except Exception:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
    logger.info("Downloaded %.0f MB → %s", os.path.getsize(_TEXT_TOWER_CACHE) / 1e6, _TEXT_TOWER_CACHE)


def _export_and_upload() -> None:
    """Load the full model, export text-only weights, upload to R2.

    Called once on the first deploy. Subsequent startups skip this entirely.
    Memory profile during export: same as the current fallback path (~5 GB peak).
    """
    logger.info(
        "Text tower not found in R2 — exporting from full model (first-time setup). "
        "This deploy will use ~5 GB RAM. All subsequent restarts will use ~800 MB."
    )
    model, _, _ = open_clip.create_model_and_transforms(
        "ViT-H-14", pretrained="laion2b_s32b_b79k"
    )
    text_state = {k: v for k, v in model.state_dict().items() if not k.startswith("visual.")}
    size_mb = sum(v.numel() * v.element_size() for v in text_state.values()) / 1e6
    logger.info("Text tower extracted: %.0f MB — saving to %s", size_mb, _TEXT_TOWER_CACHE)
    tmp = _TEXT_TOWER_CACHE + ".tmp"
    try:
        torch.save({"state_dict": text_state, "model": "ViT-H-14", "pretrained": "laion2b_s32b_b79k"}, tmp)
        os.replace(tmp, _TEXT_TOWER_CACHE)  # atomic — no partial file at cache path if OOM/killed
    except Exception:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
    del text_state, model
    gc.collect()

    logger.info("Uploading text tower to R2: %s", _TEXT_TOWER_R2_KEY)
    client, bucket = _r2_client()
    client.upload_file(_TEXT_TOWER_CACHE, bucket, _TEXT_TOWER_R2_KEY)
    logger.info("Text tower uploaded — future restarts will download this file (~350 MB)")


def _get_or_create_text_tower() -> str:
    """Ensure the text tower checkpoint exists locally. Returns its path."""
    if os.path.exists(_TEXT_TOWER_CACHE):
        logger.info("Text tower checkpoint cached locally at %s", _TEXT_TOWER_CACHE)
        return _TEXT_TOWER_CACHE

    if _exists_in_r2():
        _download_from_r2()
    else:
        _export_and_upload()

    return _TEXT_TOWER_CACHE


def load() -> None:
    """Load the CLIP text encoder into memory."""
    global _model, _tokenizer
    with _lock:
        if _model is not None:
            _ready.set()
            return

        if _TEXT_TOWER_R2_KEY:
            path = _get_or_create_text_tower()
            # 1. Create full fp32 model (no pretrained download).
            model, _, _ = open_clip.create_model_and_transforms("ViT-H-14", pretrained=None)
            # 2. Drop the visual encoder while still in fp32 so its pages (~1.7 GB)
            #    are returned to the OS before we allocate the fp16 text tower.
            #    Calling malloc_trim here is critical — without it, glibc holds the
            #    freed pages in its pool and they count against Railway's RSS limit.
            del model.visual
            gc.collect()
            _malloc_trim()
            # 3. Convert only the text tower to fp16 (~1.4 GB → 700 MB).
            model = model.half()
            # 4. Load the fp16 checkpoint and overwrite the random weights.
            ckpt = torch.load(path, map_location="cpu", weights_only=True)
            model.load_state_dict(ckpt["state_dict"], strict=False)
            del ckpt
            gc.collect()
            _malloc_trim()
        else:
            logger.warning(
                "TEXT_TOWER_R2_KEY not set — loading full ViT-H/14 (~8 GB peak). "
                "Set TEXT_TOWER_R2_KEY=models/vit_h14_text_tower.pt on Railway to "
                "reduce memory from ~8 GB peak / ~2 GB steady to ~3.5 GB peak / ~1.5 GB steady."
            )
            model, _, _ = open_clip.create_model_and_transforms(
                "ViT-H-14", pretrained="laion2b_s32b_b79k"
            )
            del model.visual
            gc.collect()
            _malloc_trim()

        _model = model.eval()
        _tokenizer = open_clip.get_tokenizer("ViT-H-14")
        logger.info("CLIP text encoder ready.")
        _ready.set()


def encode_text(query: str) -> list[float]:
    """Return 1024-dim L2-normalised embedding for query text.

    Encodes the query under each prompt template, averages the resulting
    unit vectors, then re-normalises.  Blocks until model is ready.
    """
    _ready.wait()
    query = query.strip()
    templates = list(_PROMPT_TEMPLATES)
    if _HUMAN_TERMS & set(query.lower().split()):
        templates.append(_HUMAN_EXTRA_TEMPLATE)
    texts = [t.format(query) for t in templates]
    tokens = _tokenizer(texts)
    with torch.no_grad():
        features = _model.encode_text(tokens)
        features = features / features.norm(dim=-1, keepdim=True)
        avg = features.mean(dim=0)
        avg = avg / avg.norm()
    return avg.cpu().tolist()
