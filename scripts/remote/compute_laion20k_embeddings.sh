#!/usr/bin/env bash
set -euo pipefail

# Compute CLIP ViT-B/32 embeddings for local laion20k image cache.
# Output format follows project projection expectation:
#   configured OUT_DIR/*.npy

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=/dev/null
source "${SCRIPT_DIR}/lib.sh"

IMG_ROOT="${IMG_ROOT:-${LAION_IMG_ROOT}}"
OUT_DIR="${OUT_DIR:-${LAION_EMBEDDING_OUT_DIR}}"
BATCH_SIZE="${BATCH_SIZE:-${CLIP_BATCH_SIZE}}"
: "${IMG_ROOT:?Set IMG_ROOT or LAION_IMG_ROOT}"
: "${OUT_DIR:?Set OUT_DIR or LAION_EMBEDDING_OUT_DIR}"
export IMG_ROOT OUT_DIR BATCH_SIZE
mkdir -p "${OUT_DIR}"

python - <<'PY'
from pathlib import Path
import numpy as np
import torch
from PIL import Image
import clip
import os

img_root = Path(os.environ["IMG_ROOT"])
out_dir = Path(os.environ["OUT_DIR"])
batch_size = int(os.environ["BATCH_SIZE"])
out_dir.mkdir(parents=True, exist_ok=True)

files = sorted([p for p in img_root.rglob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png"}])
print(f"image_count={len(files)}")
if not files:
    raise SystemExit("No images found under IMG_ROOT")

device = "cuda" if torch.cuda.is_available() else "cpu"
model, preprocess = clip.load("ViT-B/32", device=device, jit=False)
model.eval()

all_emb = []
all_idx = []
valid_paths = []
for i in range(0, len(files), batch_size):
    batch = files[i:i + batch_size]
    imgs = []
    idxs = []
    for j, fp in enumerate(batch):
        try:
            im = Image.open(fp).convert("RGB")
            imgs.append(preprocess(im))
            idxs.append(i + j)
            valid_paths.append(str(fp))
        except Exception:
            continue
    if not imgs:
        continue
    x = torch.stack(imgs, dim=0).to(device)
    with torch.no_grad(), torch.inference_mode():
        z = model.encode_image(x).float().cpu().numpy()
    all_emb.append(z)
    all_idx.append(np.asarray(idxs, dtype=np.int64))
    if (i // batch_size) % 10 == 0:
        print(f"processed={min(i + batch_size, len(files))}/{len(files)}")

emb = np.concatenate(all_emb, axis=0).astype(np.float32)
idx = np.concatenate(all_idx, axis=0)
np.save(out_dir / "laion20k.npy", emb)
np.save(out_dir / "laion20k_idx.npy", idx)
with open(out_dir / "laion20k_paths.txt", "w", encoding="utf-8") as f:
    for p in valid_paths:
        f.write(p + "\n")
print(f"saved_emb_shape={emb.shape}")
print(f"saved_to={out_dir}")
PY
