# Does the passage support the claim?

NewsCheck has two tasks. The passage ranker chooses what to read. The optional MiniLM assistant suggests how one passage relates to a claim. A reviewer decides what the evidence establishes. The evaluations below measure model suggestions. [Recorded results](../artifacts/verification_metrics.json) · [Evaluator](../scripts/evaluate_verification.py)

## Three tests on the same local assistant

| Test | What we measured | Result |
| --- | --- | --- |
| Later news from three additional publishers | Rank a dated pool of candidate passages, then compare the first passage with the claim. A successful directional answer needs both the correct suggestion and the expected cited passage. | The intended passage ranked first on all six answerable claims. Four of nine total claims received a directional suggestion. All four had the correct direction and citation. The two answerable UK broadband claims and three uncovered details received an inconclusive result. |
| Existing nine-topic demonstration | Send the primary-source summaries retrieved for each of 24 team-written queries to the assistant separately. For this diagnostic only, count high-scoring directions in both senses as mixed. | Six of nine accurate paraphrases were marked supported. One was incorrectly marked refuted, one mixed and one inconclusive. Six of nine changed claims were marked refuted and three inconclusive. All six uncovered claims were inconclusive. |
| VitaminC evidence reversals | Keep a claim fixed and supply two different excerpts with opposite reference labels. Count how often the model gets both directions right. | Both directions were correct on **13 of 200 pairs**. On 145 pairs the suggestion was the same for both versions, including cases where both were inconclusive. Across 400 passages, 107 received a directional suggestion, 79 of them correct. |

On the nine-claim pilot, **coverage** is 4/9. **Cited precision** is 4/4. The denominator of four is too small for a general accuracy estimate. The team wrote these examples with knowledge of the reports. They provide a reproducible check on later events and different publishers. A blind student or journalist evaluation still needs independently prepared cases and judgments. [Held-out claims and cited excerpts](evaluation/later_news.json) · [Separate scoring key](evaluation/later_news_key.json)

The fixed nine-topic demonstration uses the earlier project-written summaries. For example, the model treated “Zverev lost to Alcaraz” as a contradiction of a sentence saying Alcaraz defeated Zverev. Opening the source and comparing who did what remains important. The dashboard shows suggestions per passage. [Original fixed queries](../scripts/evaluate_claim_lookup.py)

### How we chose the later news

The nine reference articles in the earlier demonstration run through 25 November 2026. We selected a later euro-area statistics release from the European Central Bank on 26 November, a cricket result reported by the ICC on 30 November, and a UK broadband publication from Ofcom on 1 December. Each held-out document supplies one short attributed excerpt. The three domains and source IDs differ from the nine-reference-article library. We created one paraphrase, one changed detail, and one claim with an unaddressed detail for each event. The answer key applies to the supplied evidence. [ECB release](https://www.ecb.europa.eu/press/stats/md/html/ecb.md2610~4bad1d63b5.en.html) · [ICC report](https://www.icc-cricket.com/news/top-ranking-confirmed-as-england-celebrate-series-triumph) · [Ofcom release](https://www.ofcom.org.uk/phones-and-broadband/coverage-and-speeds/nine-in-10-homes-can-now-get-gigabit-broadband)

The pilot ranks these excerpts alongside the earlier library's 25 summaries. Depending on the claim date, 26–28 passages are available. Each claim goes through the saved ranker and the same single-passage comparison function the reviewer can invoke. The answer key is read after predictions are recorded. The archive of previously rated claims is excluded from retrieval. The pilot supplies the source documents, so discovering sources on the live web and the quality of independent human decisions remain separate questions.

### VitaminC sampling

We used the authors' English test release, kept real Wikipedia revisions and grouped rows by case ID and claim. Each eligible case has one distinct supporting and one distinct refuting excerpt for the same wording. We kept the first qualifying claim in sorted order per case, then drew 200 of 4,954 eligible cases with seed 42. The published MiniLM model and its 0.90 threshold were fixed for all evaluations. We report passage-level coverage and correctness together because many pairs received an inconclusive suggestion. This test file has already been inspected. Reserve fresh cases if you change the model or threshold. No Wikipedia passages are redistributed here. [VitaminC paper](https://aclanthology.org/2021.naacl-main.52/) · [Author dataset](https://huggingface.co/datasets/tals/vitaminc) · [Data terms](https://github.com/TalSchuster/VitaminC/blob/main/DATA_LICENSE)

## Reproduce the figures

Set up the passage assistant in the project virtual environment. Download the public test JSONL to the ignored raw-data directory and run the benchmark from the project root. The script verifies the dataset's SHA-256 digest. The result records the model revision, decision threshold, source-pool fingerprint, per-claim outcomes for the later-news pilot, and benchmark counts. [Assistant setup](STANCE.md)

```sh
mkdir -p data/raw
curl -fL 'https://huggingface.co/datasets/tals/vitaminc/resolve/main/test.jsonl' -o data/raw/vitaminc-test.jsonl
python scripts/evaluate_verification.py benchmark --vitaminc data/raw/vitaminc-test.jsonl
```

## Run a blind evaluation with a teammate

1. A teammate chooses new events and publishers after the reference collection's cutoff. Put sourced excerpts with dates and independent claims with assessment dates in a private pack, following the published example. Include unrelated documents and claims the available evidence cannot settle. Exclude later fact-checks, syndicated copies and alternative URLs covering a training or evaluation event. Evaluate distinct events together when reporting uncertainty.
2. A second teammate reads the original documents, records the expected outcome and the IDs of the specific excerpts that justify it, and keeps the key separate. The pack used by the prediction command must contain only candidate documents and queries. Write the key and freeze the selection before inspecting model or reviewer output.
3. On the laptop, generate a new prediction file. The command refuses to overwrite a previous run. Every case uses only passages published by its assessment date. Exact archived claims, duplicate case IDs, reused reference publishers and archive review URLs are rejected. Near-duplicate stories and publisher aliases need a manual check.
4. Once decisions are frozen, apply the independent key. All claims must be accounted for. Give credit for an issued supported/refuted answer only if its direction matches and it cites an accepted excerpt. Report cited precision alongside the fraction of all claims that received a directional answer. Multiple supported/refuted readings of one source do not constitute independent confirmation.

```sh
python scripts/evaluate_verification.py predict --pack experiments/blind/pack.json --output experiments/blind/predictions.json
python scripts/evaluate_verification.py score --pack experiments/blind/pack.json --key experiments/blind/key.json --predictions experiments/blind/predictions.json
```

To assess a human reviewer, have them record exactly one decision per frozen claim in NewsCheck, including explicit insufficient-evidence decisions, and export the log. The scorer accepts the export below. It matches the claim text and recognizes a cited excerpt by the original URL and the recorded passage containing the accepted text. Exported decisions and independently prepared keys should be kept separately. A legitimate alternative source should be adjudicated independently and documented before reporting any revised score. The example's binary coverage metric counts supported and refuted decisions. Conflicting and insufficient decisions fall outside this denominator.

```sh
python scripts/evaluate_verification.py score --pack experiments/blind/pack.json --key experiments/blind/key.json --reviews experiments/blind/exported-reviews.json
```
