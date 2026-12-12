"""Install the pinned local BGE-M3 bundle for the explicit 'Tìm nguồn khác' action."""

import argparse
import hashlib
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "apps/backend"))
from search.deep_assets import MODEL_REVISION, model_files, verify_model_files
from search.prepare_bge import model_directory


def fetch(url, path, digest):
    checksum = hashlib.sha256()
    with urlopen(url, timeout=90) as src, path.open("xb") as dest:
        while chunk := src.read(1024 * 1024):
            checksum.update(chunk)
            dest.write(chunk)
    if checksum.hexdigest() != digest:
        raise ValueError(f"Checksum mismatch for {path.name}")


def acquire(directory):
    # This is the original pinned checkpoint conversion. It operates on weights alone.
    sys.path.insert(0, str(ROOT / "evals/vietnamese-journeys/public-fusion"))
    from wide_encode import GRAPH_REPOSITORY, GRAPH_REVISION, WEIGHTS_REVISION, WEIGHTS_SHA256, materialize_bge
    from search.deep_assets import GRAPH_SHA256, PROJECTION_SHA256, TOKENIZER_SHA256

    hf = "https://huggingface.co"
    fetch(f"{hf}/BAAI/bge-m3/resolve/{MODEL_REVISION}/tokenizer.json", directory / "tokenizer.json", TOKENIZER_SHA256)
    fetch(f"{hf}/BAAI/bge-m3/resolve/{MODEL_REVISION}/colbert_linear.pt",
          directory / "colbert_linear.pt", PROJECTION_SHA256)
    template = directory / "template.onnx"
    checkpoint = directory / "checkpoint.safetensors"
    fetch(f"{hf}/{GRAPH_REPOSITORY}/resolve/{GRAPH_REVISION}/onnx/model.onnx", template, GRAPH_SHA256)
    fetch(f"{hf}/BAAI/bge-m3/resolve/{WEIGHTS_REVISION}/model.safetensors", checkpoint, WEIGHTS_SHA256)
    materialize_bge(template, checkpoint, directory / "model.onnx")


def install(destination, source=None):
    paths = model_files(destination, None, None)
    try:
        verify_model_files(paths)
        return
    except (FileNotFoundError, ValueError):
        pass
    destination.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination, prefix=".bge-m3-") as staging:
        stage = Path(staging)
        if source:
            for path in model_files(source, None, None):
                shutil.copyfile(path, stage / path.name)
        else:
            acquire(stage)
        verify_model_files(model_files(stage, None, None))
        # Install the graph last so a new installation is visible only once its weights exist.
        for target in (*paths[1:], paths[0]):
            (stage / target.name).replace(target)


def main():
    local = (Path(os.getenv("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "KhoTriThuc"
             if os.name == "nt" else Path("/var/lib/kho-tri-thuc"))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", type=Path,
                        default=Path(os.getenv("SEARCH_DEEP_MODEL_DIR") or local / "models" / "bge-m3"))
    parser.add_argument("--from-dir", type=Path, help="Copy the four verified model files from local storage.")
    args = parser.parse_args()
    if os.getenv("SEARCH_DEEP_MODEL_DIR") == "" and "--model-dir" not in sys.argv:
        print("Deep source search is disabled by SEARCH_DEEP_MODEL_DIR.")
        return
    install(args.model_dir, args.from_dir)
    print(f"Verified BGE-M3 {MODEL_REVISION} in {args.model_dir}")
    reranker = model_directory()
    if not reranker or not (reranker / "onnx/model_quantized.onnx").is_file():
        print("Install the local pair reranker with python -m search.prepare_bge from apps/backend.")


if __name__ == "__main__":
    main()
