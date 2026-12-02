"""Suggest how one English passage relates to one claim, using local model files."""

from functools import lru_cache
from importlib.util import find_spec
import json
import os
from pathlib import Path
import platform

import numpy as np

MODEL_ID = "cross-encoder/nli-MiniLM2-L6-H768"
MODEL_REVISION = "b95119ce93d3e065de6214e38cd4a97b0f2f2c6d"
MODEL_PATH = Path(__file__).resolve().parents[1] / "data" / "raw" / "stance" / MODEL_REVISION
SCORE_THRESHOLD = 0.90
SETUP_MESSAGE = "Set up passage comparison with python scripts/setup_stance.py."


def model_filename():
    machine = platform.machine().casefold()
    if machine in {"arm64", "aarch64"}:
        return "onnx/model_qint8_arm64.onnx"
    if machine in {"amd64", "x86_64"}:
        return "onnx/model_quint8_avx2.onnx"
    return None


def stance_available():
    """Cheap setup check; opening an article never loads or downloads the model."""
    filename = model_filename()
    return bool(filename and all((MODEL_PATH / name).is_file()
                                 for name in ("config.json", "tokenizer.json", filename))
                and all(find_spec(package) for package in ("onnxruntime", "tokenizers")))


@lru_cache(maxsize=1)
def _load():
    if not stance_available():
        raise RuntimeError(SETUP_MESSAGE)
    try:
        import onnxruntime as ort
        from tokenizers import Tokenizer

        config = json.loads((MODEL_PATH / "config.json").read_text(encoding="utf-8"))
        labels = {int(index): name for index, name in config["id2label"].items()}
        if set(labels.values()) != {"entailment", "neutral", "contradiction"}:
            raise ValueError("Unexpected model labels")
        max_tokens = config["max_position_embeddings"] - config["pad_token_id"] - 1
        tokenizer = Tokenizer.from_file(str(MODEL_PATH / "tokenizer.json"))
        tokenizer.no_truncation()
        tokenizer.no_padding()
        options = ort.SessionOptions()
        options.intra_op_num_threads = min(4, os.cpu_count() or 1)
        session = ort.InferenceSession(str(MODEL_PATH / model_filename()), sess_options=options,
                                       providers=["CPUExecutionProvider"])
    except Exception as error:
        # Native runtimes and malformed model files raise backend-specific errors.
        raise RuntimeError(f"The local passage model could not be opened. {SETUP_MESSAGE}") from error
    return tokenizer, session, labels, max_tokens


def compare_passage(claim, passage):
    """Return a reading suggestion for one passage, preserving the complete input."""
    if not isinstance(claim, str) or not claim.strip():
        raise ValueError("Enter a claim to compare.")
    if not isinstance(passage, str) or not passage.strip():
        raise ValueError("Select a source passage to compare.")
    tokenizer, session, labels, max_tokens = _load()
    pair = tokenizer.encode(passage.strip(), claim.strip())
    if len(pair.ids) > max_tokens:
        raise ValueError(f"The passage and claim exceed the {max_tokens}-token limit. "
                         "Choose a shorter self-contained passage or claim.")
    arrays = {"input_ids": pair.ids, "attention_mask": pair.attention_mask,
              "token_type_ids": pair.type_ids}
    feeds = {node.name: np.asarray([arrays[node.name]], dtype=np.int64)
             for node in session.get_inputs()}
    logits = session.run(["logits"], feeds)[0][0]
    weights = np.exp(logits - np.max(logits))
    best = int(np.argmax(weights))
    if weights[best] / weights.sum() >= SCORE_THRESHOLD:
        if labels[best] == "entailment":
            return "Suggests support"
        if labels[best] == "contradiction":
            return "Suggests contradiction"
    return "Inconclusive"
