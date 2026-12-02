# Article datasets

## Training data

Use the ISOT lab’s `Fake.csv` and `True.csv` in `data/raw/`. The team’s local copies contain 23,481 fake-labelled rows and 21,417 real-labelled rows. Training uses article bodies as input. Titles group related stories during splitting. Each CSV’s SHA-256 fingerprint, cleaning counts, class counts and split sizes are recorded in `artifacts/metrics.json`. [University of Victoria ISOT data and download](https://onlineacademiccommunity.uvic.ca/isot/2022/11/27/fake-news-detection-datasets/)

ISOT collected the real-labelled articles from Reuters and the fake-labelled articles from sites flagged as unreliable. The collection focuses mostly on politics and world news from 2016–2017. Removing datelines and credits reduces obvious source cues. Differences in writing style and editorial coverage can still influence a prediction. The dataset authors request attribution to Ahmed, Traore and Saad’s 2017 and 2018 publications, listed in their dataset description. [Authors’ dataset description](https://onlineacademiccommunity.uvic.ca/isot/wp-content/uploads/sites/7295/2023/02/ISOT_Fake_News_Dataset_ReadMe.pdf)

## Independent evaluation

`scripts/evaluate_external.py` evaluates the trained classifier against a second collection. The data source, label mapping, exclusions and results are recorded in `artifacts/external_metrics.json`. [BuzzFeed-Webis Fake News Corpus 2016](https://zenodo.org/records/1239675)

## Additional collections

Michigan and FA-KES supply additional labelled news articles for the training comparison. SciFact supplies annotated scientific evidence sentences for a separate passage-ranking model. The dashboard can search nine dated primary-source articles and the AVeriTeC archive of published reviews. Each collection has its own attribution, purpose and evaluation. [Article training comparison](ARTICLE_EXPERIMENT.md) · [Passage training](PASSAGE_MODEL.md) · [Dated sources](SOURCE_ARTICLES.md) · [Published reviews](CLAIM_INDEX.md) · [Dashboard lookup check](CLAIM_LOOKUP_EVALUATION.md)

The reference-document search draws from a small sample of the AVeriTeC training knowledge store. A separate study evaluates passage comparisons against VitaminC and later published news. [Candidate documents](CANDIDATE_DOCUMENTS.md) · [Verification evaluation](VERIFICATION_EVALUATION.md)
