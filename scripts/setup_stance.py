"""Install the optional passage comparator and verify the pinned model files."""

import argparse
import hashlib
from pathlib import Path
import shutil
import ssl
import subprocess
import sys
import tempfile
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from newscheck.stance import MODEL_ID, MODEL_PATH, MODEL_REVISION, model_filename

SHA256 = {
    "config.json": "8b0e41caff7567c0f53e6983f35591c3dec59507c9173ab125c5823394fb57f3",
    "tokenizer.json": "82139106e603ee4e1d5bc99d056ccbed5a92bc24848b1b5a7137c26e00d0dbf6",
    "onnx/model_qint8_arm64.onnx": "449024a8711a3e655cad410cb2192158f9897fc2a32b65dbb817922351150db7",
    "onnx/model_quint8_avx2.onnx": "44391a5241a62e0083c1a8899a71e69a092b95aea5ba89e14062925468eceac7",
}


def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def prepare_file(name, source_dir, context):
    target = MODEL_PATH / name
    expected = SHA256[name]
    if target.is_file() and digest(target) == expected:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    url = f"https://huggingface.co/{MODEL_ID}/resolve/{MODEL_REVISION}/{name}"
    # Stage in the target filesystem; a failed download keeps any valid file intact.
    with tempfile.TemporaryDirectory(dir=target.parent) as temporary:
        stage = Path(temporary) / "download"
        source = (source_dir / name).open("rb") if source_dir else urlopen(url, timeout=90, context=context)
        with source, stage.open("wb") as destination:
            shutil.copyfileobj(source, destination)
        if digest(stage) != expected:
            raise ValueError(f"The checksum for {name} did not match the pinned release.")
        stage.replace(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path,
                        help="Use a local copy of the pinned model files instead of downloading them.")
    args = parser.parse_args()
    filename = model_filename()
    if not filename:
        parser.exit(1, "The supplied quantized models require ARM64 or x86-64 with AVX2.\n")
    subprocess.run([sys.executable, "-m", "pip", "install", "-c", str(ROOT / "requirements.txt"),
                    "-r", str(ROOT / "requirements-stance.txt")], check=True)
    import certifi
    context = ssl.create_default_context(cafile=certifi.where())
    for name in ("config.json", "tokenizer.json", filename):
        prepare_file(name, args.source_dir, context)
    from newscheck.stance import compare_passage
    compare_passage("A bridge opened.", "A bridge opened.")
    print("Passage comparison is ready for offline use.")


if __name__ == "__main__":
    main()
