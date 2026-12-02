# Offline claim reviews

NewsCheck searches 3,499 archived AVeriTeC claims from the training and development releases. Their fact-check links span 47 publisher domains. Of those claims, 3,392 include at least one retained research question and source URL, for 8,434 question–source references in total. The counts describe archived citations. Multiple records can cite the same document. The lookup runs on a CPU without an API key. [Bundled index](../artifacts/claim_reviews.json)

## What the dashboard displays

**Check a claim** and **Screen article** use the same archive search. The dashboard shows the archived assessment only when the submitted wording matches the stored claim after Unicode, case and whitespace normalization. Punctuation is preserved. A card includes the archived claim, the publisher’s fact-check link, its estimated claim date when available, and the research questions and sources retained for that record. The date describes the claim’s estimated first appearance.

For similar wording, the dashboard links to the review and withholds the archived rating. Related results leave the submitted statement unverified. A different number, date or negation may change its meaning even where many words match. If neither archive records nor dated source notes match closely enough, the dashboard reports **Insufficient evidence**. Checking the publisher’s current article and linked documents needs an internet connection. [Search implementation](../newscheck/evidence.py) · [Separate library of dated source notes](SOURCE_ARTICLES.md)

## Source, attribution and reuse

Thirteen normalized claim wordings in this snapshot have more than one recorded assessment. For an exact match, NewsCheck flags the disagreement and shows different assessments first, with links to their individual reviews. A human can check whether dates, context or underlying evidence explain the difference.

Michael Schlichtkrull, Zhijiang Guo and Andreas Vlachos published *AVeriTeC: A Dataset for Real-world Claim Verification with Evidence from the Web* at NeurIPS 2023. The authors released the data under Creative Commons Attribution–NonCommercial 4.0 International. NewsCheck distributes an adapted metadata subset for educational, noncommercial use. Preserve the attribution, licence and modification notice when redistributing the subset. Linked publisher content has its own terms. [Dataset and authors](https://fever.ai/dataset/averitec.html) · [Paper](https://openreview.net/forum?id=fKzSz0oyaI) · [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)

The index retains claim wording, AVeriTeC annotation, estimated claim date, fact-check URL and eligible question–source pairs. The build script derives publisher domains from the URLs, including recognized web-archive links. It drops incomplete review records, duplicate claim/URL/label combinations and repeated question/URL pairs within a review. A research link records the source associated with an archived question. The dashboard does not revalidate those pages or infer their meaning at query time.

## Rebuild the index

Download the pinned development and training JSON files. In the project’s Python environment, run the command below. The bundled JSON records the source revision and SHA-256 digest of each input. The app builds a sparse TF-IDF index in memory and reuses it across queries. The raw release files stay outside Git. [Pinned development file](https://huggingface.co/chenxwh/AVeriTeC/resolve/caff402842175276256f21e70fc55d42c8b7eee1/data/dev.json) · [Pinned training file](https://huggingface.co/chenxwh/AVeriTeC/resolve/caff402842175276256f21e70fc55d42c8b7eee1/data/train.json)

```sh
python scripts/build_evidence.py /path/to/dev.json /path/to/train.json
```
