"""Pins for the offline BGE-M3 CPU bundle used by deep search."""

import hashlib
from pathlib import Path
from zipfile import ZipFile

MODEL_REVISION = "5617a9f61b028005a4858fdac845db406aefb181"
GRAPH_SHA256 = "8abc48c79bda16d715a7ea838f91b21a97bf22c8f80ad1d11d7701f78ecbad1d"
EXTERNAL_DATA_SHA256 = "79d982f5ee30bbbe3d48ca0ab4597144b69891f19523e34af2ee525fba0fbd06"
TOKENIZER_SHA256 = "21106b6d7dab2952c1d496fb21d5dc9db75c28ed361a05f5020bbba27810dd08"
PROJECTION_SHA256 = "19bfbae397c2b7524158c919d0e9b19393c5639d098f0a66932c91ed8f5f9abb"
WIDTH = 1024


def model_files(model_dir, tokenizer_path, projection_path):
    """Resolve a colocated model bundle or reuse independently stored local assets."""
    directory = Path(model_dir).expanduser().resolve()
    return (
        directory / "model.onnx",
        directory / "model.onnx_data",
        Path(tokenizer_path).expanduser().resolve() if tokenizer_path else directory / "tokenizer.json",
        Path(projection_path).expanduser().resolve() if projection_path else directory / "colbert_linear.pt",
    )


def verify_model_files(files):
    # Check all sizes before hashing the 2.27 GB external weights.
    for path, size in zip(files, (745_085, 2_266_886_160, 17_098_108, 2_100_674), strict=True):
        if path.stat().st_size != size:
            raise ValueError("Unexpected size for a BGE-M3 model file")
    for path, expected in zip(
        files, (GRAPH_SHA256, EXTERNAL_DATA_SHA256, TOKENIZER_SHA256, PROJECTION_SHA256), strict=True
    ):
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                raise ValueError("BGE-M3 model file differs from the pinned SHA-256")


def read_projection(path, np):
    """Read only the verified contiguous tensors, without deserializing pickle."""
    with ZipFile(path) as archive:
        if archive.read("colbert_linear/byteorder") != b"little":
            raise ValueError("Unexpected ColBERT projection byte order")
        weight = np.frombuffer(archive.read("colbert_linear/data/0"), dtype="<f2").reshape(WIDTH, WIDTH)
        bias = np.frombuffer(archive.read("colbert_linear/data/1"), dtype="<f2").reshape(WIDTH)
    return np.ascontiguousarray(weight.T, dtype=np.float32), bias.astype(np.float32)
