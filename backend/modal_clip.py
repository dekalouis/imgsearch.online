"""
Modal serverless function for CLIP image embeddings.

Deploy:  modal deploy modal_clip.py
Test:    modal run modal_clip.py

Runs open_clip ViT-H/14 (laion2b_s32b_b79k) on a T4 GPU in float16.
Outputs 1024-dim L2-normalised embeddings.
"""

import modal
from fastapi import HTTPException, Request

app = modal.App("imgsearch-clip")

clip_image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("open-clip-torch==2.29.0", "torch==2.5.1", "Pillow>=10.0", "fastapi[standard]")
)


@app.cls(
    image=clip_image,
    gpu="T4",
    scaledown_window=300,        # keep warm 5 min between calls
    timeout=90,                  # ViT-H/14 is slower than L/14
    secrets=[modal.Secret.from_name("imgsearch-secrets")],
)
@modal.concurrent(max_inputs=15)  # conservative for H/14 memory footprint
class ClipEncoder:
    @modal.enter()
    def load_model(self):
        import open_clip
        import torch

        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model, _, self.preprocess = open_clip.create_model_and_transforms(
            "ViT-H-14", pretrained="laion2b_s32b_b79k"
        )
        # float16 halves memory and speeds up T4 inference with no accuracy loss
        self.model = self.model.to(self.device).eval().half()

    @modal.fastapi_endpoint(method="POST")
    def embed(self, request: Request, data: dict) -> dict:
        import base64
        import io
        import os

        import torch
        from PIL import Image

        secret = os.environ.get("MODAL_CLIP_SECRET", "")
        if secret:
            auth = request.headers.get("Authorization", "")
            if auth != f"Bearer {secret}":
                raise HTTPException(status_code=401, detail="Unauthorized")

        image_b64 = data["image_b64"]
        image_bytes = base64.b64decode(image_b64)
        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        image_tensor = self.preprocess(image).unsqueeze(0).to(self.device).half()

        with torch.no_grad():
            embedding = self.model.encode_image(image_tensor)
            embedding = embedding / embedding.norm(dim=-1, keepdim=True)

        return {"embedding": embedding[0].cpu().float().tolist()}
