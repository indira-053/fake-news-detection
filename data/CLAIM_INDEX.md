# Offline claim reviews

The dashboard searches 3,499 reviewed claims from the AVeriTeC development and training releases. The records link to fact-check articles across 47 publishing domains. The index is bundled in `artifacts/claim_reviews.json` and works on a CPU without an API key. Opening a cited article requires internet access.

The linked fact-check covers the wording displayed on its card. The annotation shown is the AVeriTeC annotators’ assessment for that wording. Different people, numbers, dates or negation can reverse a claim even when a search scores it highly. The date describes the estimated first appearance of the claim. Some records lack a date. Coverage depends on the historical collection.

## Source, attribution and reuse

Michael Schlichtkrull, Zhijiang Guo and Andreas Vlachos, *AVeriTeC: A Dataset for Real-world Claim Verification with Evidence from the Web*, NeurIPS 2023. The authors released the data under the Creative Commons Attribution–NonCommercial 4.0 International licence. This project distributes an adapted metadata subset for educational, noncommercial use. Preserve the attribution, licence link and modification notice when redistributing the subset. [Dataset and author credits](https://fever.ai/dataset/averitec.html) · [Paper](https://openreview.net/forum?id=fKzSz0oyaI) · [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)

We retained the claim wording, AVeriTeC annotation, estimated claim date and fact-checking article link from the development and training files. We derived the publisher domain from the original review address, including when the link points to a web archive. We excluded incomplete entries and duplicate claim, link and label combinations. Each publisher retains its own terms for its linked article. The dashboard uses TF-IDF lexical search over the retained wording.

## Rebuild the index

The published result was built from the [pinned development JSON](https://huggingface.co/chenxwh/AVeriTeC/resolve/caff402842175276256f21e70fc55d42c8b7eee1/data/dev.json) and [pinned training JSON](https://huggingface.co/chenxwh/AVeriTeC/resolve/caff402842175276256f21e70fc55d42c8b7eee1/data/train.json). Download both files and run the following command from the project folder.

```bash
python scripts/build_evidence.py /path/to/dev.json /path/to/train.json
```

The bundled JSON records the source revision and the SHA-256 digest of each input. The search creates a sparse index in memory on first use and reuses it for later queries.
