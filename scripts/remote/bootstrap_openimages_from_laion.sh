#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=/dev/null
source "${SCRIPT_DIR}/lib.sh"

SRC="${SRC:-${LAION_BOOTSTRAP_SRC}}"
OUT="${OUT:-${OPENIMAGES_BOOTSTRAP_OUT}}"
SRC_PATHS="${SRC_PATHS:-${LAION_BOOTSTRAP_SRC_PATHS}}"
PYTHON_BIN="${PYTHON_BIN:-${REMOTE_PYTHON_BIN}}"
: "${SRC:?Set SRC or LAION_BOOTSTRAP_SRC}"
: "${OUT:?Set OUT or OPENIMAGES_BOOTSTRAP_OUT}"
export SRC OUT SRC_PATHS
mkdir -p "${OUT}"

if [[ -n "${REMOTE_CONDA_BASE}" && -f "${REMOTE_CONDA_BASE}/etc/profile.d/conda.sh" ]]; then
  # shellcheck source=/dev/null
  source "${REMOTE_CONDA_BASE}/etc/profile.d/conda.sh"
  conda activate "${REMOTE_CONDA_ENV}"
  PYTHON_BIN=python
fi

"${PYTHON_BIN}" - <<'PY'
from pathlib import Path
import json
import numpy as np
import os

src = Path(os.environ["SRC"])
out = Path(os.environ["OUT"])
src_paths = os.environ.get("SRC_PATHS", "").strip()
out.mkdir(parents=True, exist_ok=True)

x = np.load(src).astype(np.float32)
np.save(out / "images.npy", x)

all_paths = None
if src_paths:
    path_file = Path(src_paths)
else:
    path_file = src.with_name(f"{src.stem}_paths.txt")
if path_file.exists():
    with open(path_file, "r", encoding="utf-8") as f:
        all_paths = [line.strip() for line in f if line.strip()]
    if len(all_paths) != x.shape[0]:
        raise RuntimeError(
            f"path count mismatch: {len(all_paths)} paths vs {x.shape[0]} embeddings in {src}"
        )
    with open(out / "images_paths.txt", "w", encoding="utf-8") as f:
        for p in all_paths:
            f.write(p + "\n")

n = x.shape[0]
idx = np.arange(n)
np.random.seed(42)
np.random.shuffle(idx)
tr = int(n * 0.8)
te = int(n * 0.9)
np.save(out / "train.npy", x[idx[:tr]])
np.save(out / "test.npy", x[idx[tr:te]])
np.save(out / "validation.npy", x[idx[te:]])

if all_paths is not None:
    split_paths = {
        "train_paths.txt": [all_paths[int(i)] for i in idx[:tr]],
        "test_paths.txt": [all_paths[int(i)] for i in idx[tr:te]],
        "validation_paths.txt": [all_paths[int(i)] for i in idx[te:]],
    }
    for name, rows in split_paths.items():
        with open(out / name, "w", encoding="utf-8") as f:
            for p in rows:
                f.write(p + "\n")

meta = {
    "source": str(src),
    "source_paths": str(path_file) if path_file.exists() else "",
    "note": "format-compatible bootstrap from local laion20k; not official OpenImages embeddings",
    "counts": {"total": int(n), "train": int(tr), "test": int(te - tr), "validation": int(n - te)},
    "path_files_saved": bool(all_paths is not None),
}
with open(out / "BOOTSTRAP_META.json", "w", encoding="utf-8") as f:
    json.dump(meta, f, ensure_ascii=False, indent=2)
print(meta)
PY
