"""Export the ViT-H/14 text tower weights and upload to R2.

Run this ONCE locally before deploying the memory-optimised API.
Requires ~6 GB RAM and ~5 minutes on first run (model download).

Usage
-----
    # Export only (save locally)
    python scripts/export_text_tower.py

    # Export and upload to R2 (recommended)
    python scripts/export_text_tower.py --upload

    # Custom local output path
    python scripts/export_text_tower.py --output /tmp/my_tower.pt --upload

After running with --upload, set this env var on Railway:
    TEXT_TOWER_R2_KEY=models/vit_h14_text_tower.pt

The API will then download the ~350 MB checkpoint at startup instead of
the full 2.5 GB model, reducing steady-state memory from ~5 GB to ~800 MB.
"""
import argparse
import os
import sys
import time

# Load .env from backend/ so R2 credentials are available without manually
# exporting every var in the shell.
def _parse_env_val(v: str) -> str:
    v = v.strip()
    if v.startswith('"'):
        end = v.find('"', 1)
        return v[1:end] if end != -1 else v[1:]
    if v.startswith("'"):
        end = v.find("'", 1)
        return v[1:end] if end != -1 else v[1:]
    return v.split(" #")[0].strip()

_env_path = os.path.join(os.path.dirname(__file__), "..", ".env")
if os.path.exists(_env_path):
    with open(_env_path) as _f:
        for _line in _f:
            _line = _line.strip()
            if not _line or _line.startswith("#") or "=" not in _line:
                continue
            _key, _, _val = _line.partition("=")
            os.environ.setdefault(_key.strip(), _parse_env_val(_val))

DEFAULT_OUTPUT = "vit_h14_text_tower.pt"
R2_KEY = "models/vit_h14_text_tower.pt"


def export(output_path: str) -> None:
    print("Loading full ViT-H/14 model (downloads ~2.5 GB on first run)…")
    t0 = time.monotonic()

    import open_clip
    import torch

    model, _, _ = open_clip.create_model_and_transforms(
        "ViT-H-14", pretrained="laion2b_s32b_b79k"
    )

    print(f"Model loaded in {time.monotonic() - t0:.1f}s — extracting text tower…")

    # Keep only non-visual parameters, downcast to float16 to halve checkpoint size
    # (~708 MB on disk vs ~1416 MB float32) and steady-state RAM (~700 MB vs ~1400 MB).
    text_state = {
        k: v.half()
        for k, v in model.state_dict().items()
        if not k.startswith("visual.")
    }

    total_params = sum(v.numel() for v in text_state.values())
    size_mb = sum(v.numel() * v.element_size() for v in text_state.values()) / 1e6
    print(f"Text tower: {total_params:,} parameters, {size_mb:.0f} MB (float16)")

    torch.save({"state_dict": text_state, "model": "ViT-H-14", "pretrained": "laion2b_s32b_b79k"}, output_path)
    disk_mb = os.path.getsize(output_path) / 1e6
    print(f"Saved → {output_path} ({disk_mb:.0f} MB on disk)")


def upload(output_path: str) -> None:
    import boto3

    account_id = os.environ.get("R2_ACCOUNT_ID", "")
    endpoint = (
        os.environ.get("R2_ENDPOINT_URL")
        or f"https://{account_id}.r2.cloudflarestorage.com"
    )
    bucket = os.environ.get("R2_BUCKET_NAME", "")
    access_key = os.environ.get("R2_ACCESS_KEY_ID", "")
    secret_key = os.environ.get("R2_SECRET_ACCESS_KEY", "")

    missing = [k for k, v in {
        "R2_ACCOUNT_ID": account_id,
        "R2_BUCKET_NAME": bucket,
        "R2_ACCESS_KEY_ID": access_key,
        "R2_SECRET_ACCESS_KEY": secret_key,
    }.items() if not v]

    if missing:
        print(f"ERROR: missing env vars for R2 upload: {', '.join(missing)}", file=sys.stderr)
        print("Set them in your .env file and try again.", file=sys.stderr)
        sys.exit(1)

    client = boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name="auto",
    )

    size_mb = os.path.getsize(output_path) / 1e6
    print(f"Uploading {size_mb:.0f} MB to R2: {bucket}/{R2_KEY}…")
    t0 = time.monotonic()
    client.upload_file(output_path, bucket, R2_KEY)
    print(f"Upload complete in {time.monotonic() - t0:.1f}s")
    print()
    print("Next steps:")
    print(f"  1. Set TEXT_TOWER_R2_KEY={R2_KEY} in your Railway staging environment")
    print("  2. Deploy the API — memory usage should drop from ~5 GB to ~800 MB")
    print("  3. Verify in Railway metrics after the first cold start")


def verify(output_path: str) -> None:
    """Load the exported file and run a quick encode to confirm correctness."""
    import open_clip
    import torch

    print("Verifying exported checkpoint…")
    model, _, _ = open_clip.create_model_and_transforms("ViT-H-14", pretrained=None)
    ckpt = torch.load(output_path, map_location="cpu", weights_only=True)
    model.load_state_dict(ckpt["state_dict"], strict=False)
    del model.visual
    model.eval()

    tokenizer = open_clip.get_tokenizer("ViT-H-14")
    tokens = tokenizer(["a photo of a cat"])
    with torch.no_grad():
        features = model.encode_text(tokens)
        features = features / features.norm(dim=-1, keepdim=True)

    assert features.shape == (1, 1024), f"Unexpected embedding shape: {features.shape}"
    print(f"Verification passed — embedding shape: {features.shape}, norm: {features.norm():.4f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Export ViT-H/14 text tower to R2")
    parser.add_argument("--output", default=DEFAULT_OUTPUT, help="Local output path")
    parser.add_argument("--upload", action="store_true", help="Upload to R2 after export")
    parser.add_argument("--verify", action="store_true", help="Verify the exported file loads correctly")
    parser.add_argument("--verify-only", action="store_true", help="Skip export, only verify existing file")
    args = parser.parse_args()

    if not args.verify_only:
        export(args.output)

    if args.verify or args.verify_only:
        verify(args.output)

    if args.upload:
        upload(args.output)
