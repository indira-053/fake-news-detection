# NewsCheck

NewsCheck is a local dashboard for checking individual statements in English news articles. Paste text, enter a public article URL, upload a digital PDF or type a claim directly. The dashboard looks for dated sources and published fact-checks, shows the wording it matched and links to the original documents. A reviewer can compare a statement with a source excerpt, give a reason for a decision, and save or export the citations. [Last week’s demo and the major project, side by side](docs/DEMO_COMPARISON.md)

## Run the demo

On the configured Mac, double-click `start.command` in Finder or run `./start.command` from the project directory. Open [the local dashboard](http://127.0.0.1:8501). Leave Terminal running during the demo. Press Control-C there to stop the server. Set `NEWSCHECK_PORT` to choose another port.

On a new machine, use Python 3.13 and the models bundled in `artifacts/`.

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1
```

For optional passage suggestions, activate the virtual environment and run `python scripts/setup_stance.py` once. The pretrained MiniLM then runs locally on CPU. [Model and setup details](data/STANCE.md)

After setup, pasted text, selectable-text PDFs, evidence lookup and evaluation work offline on a CPU. Fetching an article URL or opening an original source needs internet access. A publisher can block extraction, in which case you can paste the text. PDFs can contain up to 50 pages and must fit within 10 MB.

## Walkthrough for reviewers

1. **Screen article.** Enter the URL of JICA’s Bengaluru Pink Line report, click **Extract article text**, inspect the preview and click **Screen article**. The first result predicts **Likely real**, **Likely fake** or **Uncertain** from the whole article’s wording. Choose a **Statement to check** below it and compare the returned passages against the original. JICA distinguishes the 7.5 km section that opened from the 21.26 km planned line. [JICA report](https://www.jica.go.jp/english/overseas/india/information/press/2026/1587234_70871.html)
2. **Check a claim.** Paste the exact archived sentence below, including the punctuation, and click **Find evidence**. The AVeriTeC assessment is **Refuted**. Try changing *refused* to *agreed*. A related review can still be a useful lead, but its rating applies only to the archived wording.
3. **Record a decision.** Read the source passage and its context. If passage comparison is installed, you can ask for a model suggestion. Choose **Supported**, **Refuted**, **Insufficient evidence** or **Conflicting evidence** yourself. Save your reason and the passages you used. Saved reviews stay in a local SQLite database and can be exported as JSON.
4. **Evaluation.** Explore how whole-article classification changes across publishers, how often the ranker finds an annotated passage, and how often a suggested judgment agrees with the evidence. **How it works** includes the project comparison. [Verification tests and blind scoring](data/VERIFICATION_EVALUATION.md)

> In a letter to Steve Jobs, Sean Connery refused to appear in an apple commercial.

An exact match with a project-written source note links to the dated original. A related result leaves the submitted statement unverified. **Insufficient evidence** means the local library returned no close match. Expand **About this prediction** under the article label to inspect the wording classifier’s performance on unfamiliar publishers.

### Dashboard screenshots

**Screen article.** Read the article prediction, then inspect the dated evidence for a selected statement about Bengaluru transport.

![Whole-article prediction above the statement selector and JICA source](docs/screenshots/screen-article.png)

**Check a claim.** An exact wording match displays the archived assessment and links to the source.

![An exact match for the archived Sean Connery claim and its review](docs/screenshots/published-fact-check.png)

**Reviewer decision.** Inspect the exact passage and its source before recording a conclusion.

![Reviewer decision with a cited passage and an explanation](docs/screenshots/reviewer-decision.png)

**Evaluation.** Compare the trained passage ranker with TF-IDF on the same annotated scientific claims.

![Evidence ranking measured on scientific claims with annotated sentences](docs/screenshots/model-evaluation.png)

## What changed since the ISOT demo?

Last week’s HTML dashboard scored keyword matches, exclamation marks and capitalized words, then added a small random adjustment. A separate notebook trained a TF-IDF and Passive Aggressive classifier on ISOT’s `Fake.csv` and `True.csv`. The folder also contained a Flask prediction endpoint. The standalone HTML page calculated its own result in the browser.

NewsCheck connects the dashboard to the running Python models and the evidence library. The reviewer can follow a claim to a source, assess the passage and keep a record of the decision. [Full comparison matrix](docs/DEMO_COMPARISON.md)

| Data | Role | What the experiment or collection shows |
| --- | --- | --- |
| ISOT and BuzzFeed–Webis | Train the baseline on ISOT. Evaluate on held-out ISOT and independently rated news from different publishers. | Forced binary accuracy drops from 98.6% on 7,594 ISOT articles to 21.4% on 1,206 BuzzFeed–Webis articles. Always choosing the majority class scores 93.9% on the latter. |
| Michigan FakeNewsAMT and FA-KES | Compare matched models trained on two and three article collections. Michigan Celebrity and BuzzFeed–Webis stay outside training and validation. | Adding FA-KES improves forced accuracy from 48.8% to 53.7% on 82 articles from reserved FA-KES publishers. It falls slightly on both external collections, so the candidate remains experimental. |
| SciFact | Train a small passage ranker on annotated scientific evidence. Evaluate on sentences from the documents supplied for each development claim. | An annotated sentence appears in the first three suggestions for 155 of 188 eligible claims (82.4%), versus 154 (81.9%) for TF-IDF similarity. This score measures retrieval within the supplied scientific abstracts. |
| AVeriTeC and dated primary sources | Search an offline archive of 3,499 previously reviewed claims and 25 project-written notes from nine dated articles. | Readers can inspect the original reviews, research links and dated source articles. Archived ratings apply to matching wording. A separate pool of nine historical candidate web passages preserves each original URL and collection provenance. |

The external results show why the wording prediction needs a separate evidence check. On BuzzFeed–Webis, the baseline issued 941 decisions after applying its uncertainty threshold. Only 151 agreed with the reference ratings (16.0%). A style prediction cannot establish whether a new local event occurred. [Baseline data and attribution](data/README.md) · [Additional article experiment](data/ARTICLE_EXPERIMENT.md) · [Passage benchmark](data/PASSAGE_MODEL.md) · [Source articles](data/SOURCE_ARTICLES.md) · [Claim archive](data/CLAIM_INDEX.md) · [Candidate documents](data/CANDIDATE_DOCUMENTS.md)

In a separate 27-query dashboard check, the expected source note ranked first for all nine paraphrases. Changing a key detail in each query still retrieved the original source and left all nine statements unverified. Of six queries about details absent from the notes, three returned tangential leads and three returned nothing. The team wrote these examples with the collection in view. Reviewers can inspect the counts in **Evaluation → Evidence ranking**. [Queries, results and limitations](data/CLAIM_LOOKUP_EVALUATION.md)

## Architecture

One Streamlit process handles extraction, local inference and retrieval. Each submitted statement can lead to a dated source, an archived review, a candidate web passage or an unresolved result. A saved review retains the reviewer’s reasoning, citations and time. The architecture guide maps the UI stages to the Python modules and explains what deployment would require. [Architecture guide](ARCHITECTURE.md)

![From article or claim input to dated passages and published reviews, with the whole-article prediction shown first for article inputs](docs/diagrams/dashboard-flow.svg)

[Dashboard flow in Mermaid](docs/diagrams/dashboard-flow.mmd)

![Separate offline training paths for the article wording classifier and evidence passage ranker](docs/diagrams/offline-training.svg)

[Offline training in Mermaid](docs/diagrams/offline-training.mmd)

## Reproduce the experiments

See the full table of datasets, source articles and the pretrained model, with each source’s role and original link. [External data sources](docs/data-sources/README.md)

The dashboard includes fitted models, aggregate metrics, attributed archive metadata, source excerpts and original project notes. Raw training and evaluation corpora stay outside Git. The raw inputs are needed only for rebuilding the experiments.

| Task | Inputs and instructions |
| --- | --- |
| Rebuild the ISOT baseline | Place `Fake.csv` and `True.csv` in `data/raw/`, then run the commands below. [ISOT setup](data/README.md) |
| Rebuild the earlier two-source experiment | With the Michigan archive available, run `python scripts/train_multisource.py --output-dir experiments/multisource`. [Michigan data](https://web.eecs.umich.edu/~mihalcea/downloads.html#FakeNews) |
| Compare the matched two- and three-source models | Run `python scripts/train_article_extension.py` after preparing the ISOT, Michigan and FA-KES files. [Inputs, splits, results and sources](data/ARTICLE_EXPERIMENT.md) |
| Rebuild and evaluate the passage ranker | Run `python scripts/train_passage_ranker.py`. [SciFact setup, attribution and metrics](data/PASSAGE_MODEL.md) |
| Evaluate passage comparison and blind reviews | Reproduce the VitaminC and later-news checks, freeze blind predictions, then score them against a separate answer key. [Evaluation instructions](data/VERIFICATION_EVALUATION.md) |
| Refresh the evidence libraries | Use the pinned AVeriTeC train and development releases to rebuild the review index. Maintain the dated article notes separately. [Archive instructions](data/CLAIM_INDEX.md) · [Article notes and selection criteria](data/SOURCE_ARTICLES.md) |

```sh
source .venv/bin/activate
python scripts/train.py
python scripts/compare.py
python scripts/evaluate_external.py
python -m unittest discover -s tests -v
```
