# NewsCheck architecture

NewsCheck runs as one Python process on a CPU. Streamlit accepts English text, a public article URL, a digital PDF or a directly entered claim. For each selected statement it searches local evidence, shows the original links and lets a reviewer record a decision with citations. After an article is submitted, the classifier displays its prediction above the statement selector. [Application entry point](app.py)

## Follow a request

![Article or claim input, source retrieval, optional passage comparison and a saved reviewer decision](docs/diagrams/dashboard-flow.svg)

[Dashboard flow in Mermaid](docs/diagrams/dashboard-flow.mmd)

| Stage | What happens | Output |
| --- | --- | --- |
| Train the wording baseline | Convert ISOT article bodies to weighted words and word pairs with TF-IDF. Fit logistic regression and choose its score cutoff on a validation set. | Saved article model with a 0.70 cutoff |
| Test additional training data | Compare matched models trained on ISOT and Michigan FakeNewsAMT, then add FA-KES. Test all three models, including the baseline, on the same held-out articles. | Errors, accuracy and share of predictions issued by collection |
| Train the passage ranker | Learn which word, phrase, name and number overlaps help rank an annotated SciFact sentence above other candidates. | Saved relevance weights and development-set benchmark |
| Screen an article | The model scores the full submitted text. | A **Likely real**, **Likely fake** or **Uncertain** wording prediction above the statement selector |
| Choose a statement | Paste English text, preview an extracted public URL or PDF and select a sentence after submitting. Alternatively, enter one statement directly in **Check a claim**. | One claim to investigate |
| Retrieve evidence | Look for notes and exact excerpts from dated primary sources, candidate web passages, and previously reviewed wording. | Source text, attribution and links to inspect |
| Compare one passage | On request, a pretrained MiniLM model reads the selected passage together with the claim. It suggests support or contradiction above its score cutoff and otherwise returns **Inconclusive**. | A reading aid for the selected passage |
| Record the decision | The reviewer chooses the outcome, cites the passages used and explains the reasoning. They can leave a claim unresolved. | A local SQLite record with the claim, decision, reason, evidence and UTC time, available for JSON export |

For example, the JICA metro report gives two distances. It gives **7.5 km** for the section that opened and **21.26 km** for the planned line. Either number can retrieve the same source. Reading the sentence alongside its context tells the reviewer which number answers the claim. [Source selection](data/SOURCE_ARTICLES.md) · [Passage comparison](data/STANCE.md) · [Review records](newscheck/reviews.py)

## What gets built offline?

![Training paths for the ISOT classifier and SciFact evidence ranker](docs/diagrams/offline-training.svg)

[Training diagram in Mermaid](docs/diagrams/offline-training.mmd)

| Artifact | How it is built | Role at runtime |
| --- | --- | --- |
| `artifacts/pipeline.joblib` | Train on 24,318 ISOT articles. Choose the cutoff on 6,075 validation articles. Matching headlines stay in the same split. | Scores whole-article wording. Short or unfamiliar text and weak scores can yield **Uncertain**. [Classifier](newscheck/model.py) |
| `artifacts/passage_ranker.json` | Fit nine lexical weights on 6,479 annotated evidence/non-evidence pairs from 321 training claims. Remove training claims that overlap the SciFact development set by document or normalized claim. | Orders candidate source notes by relevance. Relevant evidence may support or contradict the query. [Training and benchmark](data/PASSAGE_MODEL.md) |
| `artifacts/claim_reviews.json` | Extract claims, annotations, dates, review links and question–source references from a pinned AVeriTeC release. | Builds and caches a local text-search index. [Attribution and rebuild](data/CLAIM_INDEX.md) |
| `data/source_articles.json` | Write short notes from nine dated public articles, select a short verbatim excerpt from each and keep the date and source link. | Supplies summaries for retrieval and publisher wording for checking a detail. [Article selection](data/SOURCE_ARTICLES.md) |
| `data/candidate_documents.json` | Select short passages from the AVeriTeC training evidence collections and preserve their URLs and selection provenance. | Searches a small common pool of historical web documents, including distractors. Dates missing from the source data are marked unknown. [Candidate collection](data/CANDIDATE_DOCUMENTS.md) |
| Optional MiniLM model in `data/raw/stance/` | An explicit setup command installs the CPU runtime and verifies the pinned model files. | Suggests how one cited passage relates to one claim. [Setup and interpretation](data/STANCE.md) |
| `local/reviews.sqlite3` | Created when the reviewer first saves a decision. | Retains the reason, citations and time independently of the trained models. [Review storage](newscheck/reviews.py) |
| Aggregate evaluation JSON in `artifacts/` | Run the article and passage experiments with reserved evaluation data. | Supplies the tables in the **Evaluation** tab. The experimental FA-KES classifier is trained in memory. [Article experiment](data/ARTICLE_EXPERIMENT.md) |

## What the metrics measure

- **Article label agreement.** On held-out ISOT, the baseline agreed with 98.6% of the labels when forced to choose. On BuzzFeed–Webis the figure fell to 21.4%. Adding FA-KES to the matched two-source model improved accuracy on its reserved publishers from 48.8% to 53.7%, while accuracy fell slightly on both external collections. [ISOT test](artifacts/metrics.json) · [Independent test](artifacts/external_metrics.json) · [Additional data comparison](artifacts/article_extension_metrics.json)
- **Passage retrieval.** Within the supplied abstracts for 188 SciFact development claims with annotated evidence, the passage ranker put an annotated sentence in the first three for 155 claims. Plain TF-IDF did so for 154. Neither figure measures factual accuracy on news or success finding the right document on the web. [Passage benchmark](data/PASSAGE_MODEL.md)

- **Passage comparison and independent review.** VitaminC supplies pairs of evidence sentences where the correct judgment reverses for the same claim. A later-news pilot also tests with retrieved evidence. For a fresh cohort, predict or review first, then score against a separate answer key. Read citation-backed correctness together with the share of cases receiving an answer. [Method, results and blind scoring](data/VERIFICATION_EVALUATION.md)

## Running locally or online

The browser sends interactions to the Streamlit process. After installation, pasted text, PDF processing, claim lookup, the bundled models, review storage and the evaluation tables work offline. MiniLM works offline after its separate setup. URL extraction and navigation to the original publishers use the internet. Local execution needs Python, the dependencies and the bundled artifacts. A hosted deployment can use the same files with `app.py` as the entry point and Python 3.13. Persistent storage is needed to keep reviewer decisions across server replacements. The local demo holds one shared review log on the machine running Streamlit. Preserve dataset attributions and consider AVeriTeC’s noncommercial licence when choosing a use case. [Local setup](README.md#run-the-demo) · [Claim archive licence](data/CLAIM_INDEX.md) · [Streamlit deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)

Hosting the dashboard makes the existing collection searchable online. Checking breaking events as they arrive would require a source-discovery and refresh service. The current dashboard searches the distributed snapshot. Testing on later events from additional publishers and collecting independent reviewer judgments can measure its coverage across topics.
