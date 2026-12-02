# Compare a claim with a passage

NewsCheck can use an English-language MiniLM model to suggest how **one selected passage** relates to **one claim**. This optional action runs locally. Read the quoted passage, check who published it and when, and record your own conclusion.

## Setup

Install the base project requirements first. From the project directory with its virtual environment active, run:

```sh
python scripts/setup_stance.py
```

The setup installs the two optional inference dependencies, downloads approximately 85 MB of model assets, verifies SHA-256 checksums, and runs a local inference check. The first setup needs an internet connection. Subsequent passage comparisons use the files under the ignored `data/raw/stance/` directory. The script supports ARM64 and x86-64 with AVX2, where matching ONNX Runtime wheels are available. To use model files you already downloaded from the pinned release, pass `--source-dir /path/to/model`. Keep the release's file layout, including its `onnx/` subdirectory.

## Reading the suggestion

The model reads the passage first, followed by the claim, and scores entailment, contradiction and neutrality. **Suggests support** and **Suggests contradiction** require a model score of at least 0.90. Neutral predictions or lower scores display **Inconclusive**. The model accepts up to 512 tokens for the complete pair, including separators. Longer inputs prompt the reviewer to use a shorter passage, preserving qualifiers and context.

A high model score can still accompany an error. In a local check the model incorrectly suggested contradiction between a passage saying that Alcaraz defeated Zverev and a claim saying that Zverev lost to Alcaraz. Similar wording might describe a different date, speaker, jurisdiction or event. A useful citation must address the exact statement the reviewer is deciding.

## Model provenance

The project uses the pretrained `cross-encoder/nli-MiniLM2-L6-H768` model at revision `b95119ce93d3e065de6214e38cd4a97b0f2f2c6d`. Its authors trained it on English natural language inference data. The model card lists Apache-2.0. Setup fetches the original tokenizer, configuration and the quantized ONNX file for the host architecture. The project separately trained its own article classifier and passage ranker. [Pinned model card](https://huggingface.co/cross-encoder/nli-MiniLM2-L6-H768/tree/b95119ce93d3e065de6214e38cd4a97b0f2f2c6d) · [Source and model licence](https://huggingface.co/cross-encoder/nli-MiniLM2-L6-H768)
