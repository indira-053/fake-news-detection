# NewsCheck architecture

NewsCheck is a Streamlit app with two user actions. **Screen article** runs a saved Python classifier on the article’s wording. **Published fact-checks** searches for earlier reviews of a specific claim. One Python process serves the browser UI and runs both functions on a CPU. [Application entry point](app.py)

## Building the model

Think of training as a build step. Its input is a table of article bodies with labels. Its output is a file that the application can load.

| Step | What happens |
| --- | --- |
| Prepare examples | Read the two labelled ISOT article files. Clean the text, remove duplicate bodies and keep matching headlines together when dividing the articles into sets. |
| Learn from 24,318 articles | TF-IDF gives weights to words and two-word phrases. Logistic regression learns how much those features push a prediction toward each dataset label. |
| Choose when to answer | Use 6,075 separate validation articles to choose the minimum winning score. The saved cutoff is 0.70. |
| Package | Save the vocabulary, learned weights and cutoff together in `artifacts/pipeline.joblib`. The server reuses this file across requests. |

![How NewsCheck builds the classifier and evaluates it on two collections](docs/diagrams/offline-training.svg)

[Training script](scripts/train.py) · [Dataset origins and labels](data/README.md)

## Handling a request

![Article text flows to a saved classifier, while individual claims flow to an archive of published reviews](docs/diagrams/dashboard-flow.svg)

1. **Read the article.** Pasted text enters directly. For a public URL or a PDF with selectable text, the app extracts the article body and lets the user edit the preview. [Text extraction](newscheck/ingest.py)
2. **Screen its wording.** Clicking **Screen article** calls `classify(text)`. It cleans the text, converts familiar terms to weights and scores the article. A short input, too little usable English text, limited vocabulary overlap or a score below the cutoff produces **Uncertain**. Otherwise the app shows **Likely real** or **Likely fake** and the terms that most influenced the result. [Prediction code](newscheck/model.py)
3. **Look up evidence on request.** A user can select a sentence or type a claim. The search ranks similar wording among 3,499 archived claims and links to the original reviews. Each rating belongs to the archived wording. A search can also return no match. [Claim search](newscheck/evidence.py) · [Archive source](data/CLAIM_INDEX.md)

## What the results tell us

When required to choose between real and fake, the model matched the dataset label on **98.6% of 7,594** held-out ISOT articles and **21.4% of 1,206** independent BuzzFeed–Webis articles. Always choosing the more common label would score **93.9%** on that second set. The independent test shows why a wording score is a poor guide to whether a new event happened. [ISOT results](artifacts/metrics.json) · [Independent evaluation](artifacts/external_metrics.json)

## Hosting the demo

The local launcher starts Streamlit on the laptop. To give reviewers a public URL, one option is Streamlit Community Cloud. Select this repository, the `main` branch and `app.py` as the entry point, then select Python 3.13 to match the project environment. The host installs `requirements.txt` and runs the app with the model and claim archive already in Git. The raw training CSVs are only needed to rebuild the model. [Local setup](README.md#run-the-demo) · [Streamlit deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)

## Extending it to check breaking news

Hosting makes the existing prediction available online. Verifying a new event needs current evidence. For example, to check a report of an 18-month traffic diversion in Bengaluru, a future service could retrieve the dated traffic police notice, check the road and effective dates, then show the supporting passage and link. Missing or conflicting evidence would leave the claim unresolved.

At higher volume, background workers could refresh a searchable collection of notices and published reviews. The request handler would reuse those records, and a reviewer could resolve disputed matches. Before release, the team would test the service on recent claims from new publishers and measure how often its cited evidence actually supports its answers.
