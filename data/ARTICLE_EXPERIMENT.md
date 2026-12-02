# Does another article dataset improve NewsCheck?

Adding FA-KES improved performance on its own reserved publishers. Accuracy fell slightly on both external collections relative to the matched two-source model. We retained the deployed ISOT classifier as a research baseline. Its scores on unfamiliar publishers do not justify treating its outputs as factual verdicts.

## New data and evaluation design

FA-KES contains 804 English-language reports about the Syrian war. Fatima K. Abu Salem, Roaa Al Feel, Shady Elbassuoni, Mohamad Jaber and May Farah derived the labels from how reported event details matched Syrian Violations Documentation Center records, using a semi-supervised procedure. The release contains 426 true-labelled and 378 fake-labelled articles. The CSV is published under CC BY 4.0. We trained with normalized article bodies. [Original release and licence](https://zenodo.org/records/2607278) · [Authors’ paper](https://cdn.aaai.org/ojs/3254/3254-28-6303-1-10-20190531.pdf)

| Corpus | Training | Validation | Use |
| --- | ---: | ---: | --- |
| ISOT | 24,318 | 6,075 | Original grouped split, with 7,594 articles held out |
| Michigan FakeNewsAMT | 384 | 96 | Original and rewritten versions of a story stay in the same split |
| FA-KES | 363 | 197 | Three reserved publishers supply a further 82 test articles |

For FA-KES, we removed conflicting or duplicate cleaned bodies and checked for overlap with ISOT and FakeNewsAMT. We seeded a shuffle of publisher names without using their labels and reserved three publishers each for testing and validation. We removed earlier-split articles that shared a date/location pair or a long matching headline with later splits, giving the test set priority. Date and place are imperfect event identifiers. Stories about the same event can still evade these checks.

We trained a two-source control (ISOT and FakeNewsAMT) and a three-source candidate (both plus FA-KES). Both use the same fixed TF-IDF and logistic regression settings. To balance sources, the vectorizer learns from up to 128 training texts per class per corpus. The classifier sees all training texts with equal total weight per source and equal weight for each class within a source. We choose the cutoff on validation data, crediting correct decisions +1, errors −2 and abstentions 0, subject to at least 25% coverage in each validation corpus. The control cutoff was 0.55 and the candidate cutoff was 0.62. The deployed model keeps its existing 0.70 cutoff.

BuzzFeed–Webis and Michigan Celebrity contributed zero training and validation examples. We filtered possible overlaps using normalized bodies and headlines with at least eight words. The candidates used identical external test rows. Earlier experiments have already reported on these datasets, so a fresh, independently reviewed set is still needed for claims about future news.

## Results on the same test articles

Accuracy in this table counts forced binary predictions even where the dashboard would abstain. Macro F1 gives the real and fake classes equal weight.

| Collection | Articles | Majority accuracy | ISOT baseline accuracy / macro F1 | Two-source control accuracy / macro F1 | With FA-KES accuracy / macro F1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| BuzzFeed–Webis | 1,206 | 93.9% | 21.4% / .207 | 26.4% / .248 | 25.5% / .241 |
| Michigan Celebrity | 500 | 50.0% | 51.4% / .364 | 53.2% / .417 | 53.0% / .416 |
| Reserved FA-KES publishers | 82 | 51.2% | 47.6% / .359 | 48.8% / .348 | 53.7% / .523 |
| Held-out ISOT | 7,594 | 55.4% | 98.6% / .985 | 95.4% / .953 | 95.5% / .954 |

On BuzzFeed–Webis, the candidate issued 755 labels, of which only 135 (17.9%) were correct. It incorrectly labelled 620 real-rated articles fake. The deployed baseline issued 941 labels, 151 (16.0%) correct, with 790 false fake flags. A decrease in the number of false alarms must be read together with the decrease in coverage. The candidate also abstained on 67 of 82 FA-KES test articles. The full report includes the split publisher lists, checksums, confusion matrices, false-alarm counts and coverage. [Recorded results](../artifacts/article_extension_metrics.json)

## Reproduce locally

Activate the project’s Python 3.13 environment. Place the original ISOT files in `data/raw/` and the Michigan archive in `data/raw/michigan/fakeNewsDatasets.zip`. The evaluation helper downloads the pinned BuzzFeed–Webis archive on first use if needed. The FA-KES download is about 1.6 MB. [Michigan dataset](https://web.eecs.umich.edu/~mihalcea/downloads.html#FakeNews) · [ISOT setup](README.md) · [BuzzFeed–Webis archive](https://zenodo.org/records/1239675)

```sh
mkdir -p data/raw/fa-kes
curl -fL 'https://zenodo.org/records/2607278/files/FA-KES-Dataset.csv?download=1' -o data/raw/fa-kes/FA-KES-Dataset.csv
python scripts/train_article_extension.py
```

The script verifies the FA-KES release checksum, loads the saved baseline, trains both experimental models in memory and writes the aggregate JSON report. The repository contains the results and code. Raw articles are kept locally.
