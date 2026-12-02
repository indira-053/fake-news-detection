# NewsCheck architecture

NewsCheck runs as one Python process on a CPU. Streamlit accepts English text, a public article URL, a digital PDF or a directly entered claim. For each selected statement, it searches two local collections and presents results with source links. The saved article classifier is available as an optional wording experiment. [Application entry point](app.py)

## Follow a request

![Flow from article input or a typed claim to dated source notes and published fact-checks](docs/diagrams/dashboard-flow.svg)

[Dashboard flow in Mermaid](docs/diagrams/dashboard-flow.mmd)

| Stage in the dashboard | What happens | Output |
| --- | --- | --- |
| Train the wording baseline | Convert ISOT article bodies to weighted words and word pairs with TF-IDF. Fit logistic regression and choose its score cutoff on a validation set. | Saved article model with a 0.70 cutoff |
| Test additional training data | Compare matched models trained on ISOT and Michigan FakeNewsAMT, then add FA-KES. Test all three models, including the baseline, on the same held-out articles. | Errors, accuracy and share of predictions issued by collection |
| Train the passage ranker | Learn which word, phrase, name and number overlaps help rank an annotated SciFact sentence above other candidates. | Saved relevance weights and development-set benchmark |
| Choose a statement | Paste English text, preview an extracted public URL or PDF and select a sentence after submitting. Alternatively, enter one statement directly in **Check a claim**. | One claim to investigate |
| Retrieve evidence | Filter the 25 local source notes by shared words and rank the candidates. A separate TF-IDF index searches the wording of 3,499 archived AVeriTeC claims. | Up to three dated notes from different documents and up to three original published reviews with available research links |
| Interpret the result | An exact archived wording match can display the archived assessment. An exact source note links to the original document. Related results require comparison. An empty search leaves the statement unresolved. | A claim-specific evidence result and a separate, optional whole-article wording score |

The result prioritises an exact archived review, then an exact dated source note, then related material. If a query changes *7.5 km* to *21.26 km*, it may still find the same metro report. The reader must distinguish the length of the opened section from the length of the planned line. [Retrieval code](newscheck/sources.py) · [Claim matching rules](newscheck/evidence.py) · [Dated source notes](data/SOURCE_ARTICLES.md)

## What gets built offline?

![Training paths for the ISOT classifier and SciFact evidence ranker](docs/diagrams/offline-training.svg)

[Training diagram in Mermaid](docs/diagrams/offline-training.mmd)

| Artifact | How it is built | Role at runtime |
| --- | --- | --- |
| `artifacts/pipeline.joblib` | Train on 24,318 ISOT articles. Choose the cutoff on 6,075 validation articles. Matching headlines stay in the same split. | Scores whole-article wording. Short or unfamiliar text and weak scores can yield **Uncertain**. [Classifier](newscheck/model.py) |
| `artifacts/passage_ranker.json` | Fit nine lexical weights on 6,479 annotated evidence/non-evidence pairs from 321 training claims. Remove training claims that overlap the SciFact development set by document or normalized claim. | Orders candidate source notes by relevance. Relevant evidence may support or contradict the query. [Training and benchmark](data/PASSAGE_MODEL.md) |
| `artifacts/claim_reviews.json` | Extract claims, annotations, dates, review links and question–source references from a pinned AVeriTeC release. | Builds and caches a local text-search index. [Attribution and rebuild](data/CLAIM_INDEX.md) |
| `data/source_articles.json` | Write short reference notes from nine dated public articles and retain the originals’ URLs and publishers. | Supplies 25 passages whose details the reader can trace. [Article selection](data/SOURCE_ARTICLES.md) |
| Aggregate evaluation JSON in `artifacts/` | Run the article and passage experiments with reserved evaluation data. | Supplies the tables in the **Evaluation** tab. The experimental FA-KES classifier is trained in memory. [Article experiment](data/ARTICLE_EXPERIMENT.md) |

## What the metrics measure

- **Article label agreement.** On held-out ISOT, the baseline agreed with 98.6% of the labels when forced to choose. On BuzzFeed–Webis the figure fell to 21.4%. Adding FA-KES to the matched two-source model improved accuracy on its reserved publishers from 48.8% to 53.7%, while accuracy fell slightly on both external collections. [ISOT test](artifacts/metrics.json) · [Independent test](artifacts/external_metrics.json) · [Additional data comparison](artifacts/article_extension_metrics.json)
- **Passage retrieval.** Within the supplied abstracts for 188 SciFact development claims with annotated evidence, the passage ranker put an annotated sentence in the first three for 155 claims. Plain TF-IDF did so for 154. Neither figure measures factual accuracy on news or success finding the right document on the web. [Passage benchmark](data/PASSAGE_MODEL.md)

## Running locally or online

The browser sends interactions to the Streamlit process. After installation, pasted text, PDF processing, claim lookup, both models and the evaluation tables work offline. URL extraction and navigation to the original publishers use the internet. Local execution needs Python, the dependencies and the bundled artifacts. A hosted deployment can use the same files with `app.py` as the entry point and Python 3.13. Preserve dataset attributions and consider AVeriTeC’s noncommercial licence when choosing a use case. [Local setup](README.md#run-the-demo) · [Claim archive licence](data/CLAIM_INDEX.md) · [Streamlit deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)

Hosting the dashboard makes the existing collection searchable online. To verify breaking events, an extension would need to discover and refresh dated sources, retain their provenance, check whether each passage supports or contradicts the exact claim and handle conflicting or missing information. A suitable evaluation would hold out recent events and publishers and have independent reviewers check the cited evidence and the claims left unresolved.
