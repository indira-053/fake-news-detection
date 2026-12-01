# NewsCheck

NewsCheck is a local English-language news screening dashboard. A user can paste an article, extract the text of a public news URL, or upload a digital PDF. The same trained classifier screens all three. A second tool searches previously reviewed claims and links to the published fact-check.

## Run the demo

From this project folder on the configured Mac, run `./start.command` or double-click it in Finder. Open [the local dashboard](http://127.0.0.1:8501). Leave the Terminal session running during the review. Press Control-C in that terminal to stop it. Set `NEWSCHECK_PORT` to choose a different port.

For a new machine, use Python 3.13 and the saved model included in `artifacts/`.

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run app.py --server.address 127.0.0.1
```

Training and fact-check search run locally on a CPU. After setup, pasted text, PDFs, model evaluation and the bundled claim index work offline. Retrieving an article URL or opening a publisher’s fact-check uses the internet.

## Walkthrough for reviewers

1. Open **Screen article**. Paste an English article of at least 20 words, or select **Article URL** and extract the body of a public article. Inspect and edit the extracted text before pressing **Screen article**. For example, we verified extraction from [NASA’s December 2026 skywatching article](https://science.nasa.gov/solar-system/skywatching/skywatching-tips/whats-up-december-2026-skywatching-tips-from-nasa/).
2. Explain the output. The label and highlighted words describe patterns learned from the training articles. The label can be wrong even for a familiar topic. A short input, low vocabulary coverage, or weak model score can produce **Uncertain**.
3. Open **Published fact-checks**. Select a sentence from the submitted article, or try the search terms *Sean Connery Steve Jobs Apple commercial*. Compare the full reviewed claim and date, then open the original fact-check. The search can find related wording, including a claim with the opposite meaning. The annotation belongs to the archived claim.
4. Open **Evaluation** to show class counts, false positives, the independent publisher test and model comparisons. **How it works** explains the training and prediction paths.

URLs must expose readable public article text. A subscription prompt, bot block, login or JavaScript-only page can prevent extraction. Paste the text in that case. PDFs must contain selectable text and fit the 10 MB and 50-page limits. A scanned image needs transcription first.

## Dashboard screenshots

### Screen an article

For this Bengaluru traffic summary, the model returned **Uncertain** because its wording score fell below the threshold chosen during validation. The roadworks claim still needs independent evidence.

![NewsCheck showing the pasted Bengaluru summary, its Uncertain result and the reason for that result](docs/screenshots/screen-article.png)

### Find a published fact-check

Searching for *Sean Connery Steve Jobs Apple commercial* finds a related claim about a letter. The **Refuted** rating applies to the archived claim shown on the card. The button opens the publisher’s review.

![Published fact-checks tab showing the matching claim, its Refuted annotation and a link to the published review](docs/screenshots/published-fact-check.png)

### Inspect model performance

On 1,206 articles from BuzzFeed–Webis, the classifier’s binary predictions matched the reference ratings **21.4%** of the time. Always choosing the more common label would have scored **93.9%** on the same collection.

![Independent evaluation showing 1,206 articles, 21.4% accuracy, 0.207 macro F1 and the majority-label baseline](docs/screenshots/model-evaluation.png)

## Architecture

Training runs once offline. At demo time, the dashboard uses the saved model for each article. Fetching an article URL or opening a published source needs internet access.

Follow one article from input to prediction, see how the trained model is deployed, and explore what checking breaking news would require in the [architecture guide](ARCHITECTURE.md).

### Offline training and evaluation

![Training articles fit the text classifier, validation articles set its threshold and separate test articles measure its performance](docs/diagrams/offline-training.svg)

[View the training diagram’s Mermaid source](docs/diagrams/offline-training.mmd)

### Screening an article and looking up a claim

![Pasted text, URLs and PDFs feed the saved classifier. A selected sentence or a typed claim can also be searched in the local fact-check archive](docs/diagrams/dashboard-flow.svg)

[View the dashboard diagram’s Mermaid source](docs/diagrams/dashboard-flow.mmd)

### Stages and outputs

| Stage | What happens | Output |
| --- | --- | --- |
| Train offline | Clean labelled ISOT articles and keep matching headlines in the same split. Fit TF-IDF on the training articles to weight words and phrases, then train logistic regression on those weights. | Fitted vocabulary and classifier |
| Validate and save | Use a separate validation split to choose the minimum model score for issuing a label. | Saved model and uncertainty threshold |
| Test performance | Evaluate the saved model on held-out ISOT articles and a separate collection from other publishers. | Accuracy, errors by class and the share marked uncertain |
| Read an article | Paste text, enter a public article URL or upload a PDF with selectable text. Preview and edit the article body. | Article text ready to screen |
| Screen the article | Apply the saved vocabulary and classifier. Check text length, vocabulary coverage and model score. | Likely real or likely fake with influential terms, or uncertain with a reason |
| Look up a claim separately | Select or type one claim to search previously reviewed wording in the local AVeriTeC archive. | Original reviewed claim, its annotation and a fact-check link, or no matching review |

The screening label describes patterns in the article’s wording. A published fact-check provides evidence for the specific claim its author examined.

### Project layout

| Location | Purpose |
| --- | --- |
| `app.py`, `.streamlit/` | Streamlit dashboard and theme |
| `newscheck/ingest.py` | URL and PDF text extraction |
| `newscheck/model.py` | Shared normalization, prediction and uncertainty handling |
| `newscheck/evidence.py` | Search over archived claim wording |
| `scripts/` | Reproducible training, comparison, independent evaluation and index building |
| `artifacts/` | Trained pipeline, measured results and attributed claim index |
| `data/`, `tests/` | Source notes, local training inputs and regression checks |

## Reproduce the original experiment

Activate the environment and confirm that `data/raw/Fake.csv` and `data/raw/True.csv` are present. This installation includes local copies. The raw files are excluded from Git. Dataset origins and label definitions are in [the training data notes](data/README.md). The bundled claim index has separate [attribution and rebuild instructions](data/CLAIM_INDEX.md).

```sh
source .venv/bin/activate
python scripts/train.py
python scripts/compare.py
python scripts/evaluate_external.py
python -m unittest discover -s tests -v
```

The initial ISOT experiment uses 24,318 training articles, 6,075 validation articles and 7,594 test articles. A test drawn from the same collection shares publisher and period characteristics with the training set. In the separate BuzzFeed–Webis test, 1,132 articles were rated mostly true and 74 mostly false. Always predicting the more common label would score 93.9% accuracy on that collection. Use both the confusion matrix and the per-class results when presenting it.

| Frozen experiment | Test collection | Articles | Accuracy on binary predictions | Macro F1 |
| --- | --- | ---: | ---: | ---: |
| Deployed baseline | ISOT held-out articles | 7,594 | 98.6% | 0.985 |
| Deployed baseline | BuzzFeed–Webis | 1,206 | 21.4% | 0.207 |
| Two-source experiment | BuzzFeed–Webis | 1,206 | 28.9% | 0.269 |
| Two-source experiment | Michigan Celebrity | 500 | 54.6% | 0.452 |

On BuzzFeed–Webis, 948 of 1,132 mostly true articles drew a fake prediction from the baseline when forced to choose. Applying its validation threshold left 941 decisions and 265 uncertain results. Only 16.0% of those decisions agreed with the journalist rating. This project demonstrates a trained screening system and its failure to generalise to unfamiliar publishers. A reliable factual verdict for an arbitrary new article remains outside the measured capability.

The second experiment adds 384 paired, crowdsourced and genuine FakeNewsAMT articles to training. A separate 96 articles from those pairs' collection inform validation, and paired versions stay together in a split. Both training collections receive equal total weight. The Michigan Celebrity collection was reserved for testing. The result did not justify deploying a second classifier. The experiment can be repeated with `python scripts/train_multisource.py --output-dir experiments/multisource`. Its recorded evaluations are in `artifacts/multisource/`. [Original datasets and download](https://web.eecs.umich.edu/~mihalcea/downloads.html#FakeNews) · [Pérez-Rosas et al., COLING 2018](https://aclanthology.org/C18-1287/)
