# Evidence passage ranking

NewsCheck uses a small CPU model to order candidate passages for a reader who wants to inspect the source behind a claim. A passage can be relevant because it contradicts the claim. The ranking score has no truth or probability interpretation. People still need to check the source, dates, quantities and context.

## What we trained

SciFact contains scientific claims, sentences from research abstracts, and annotator-selected evidence sentences. The model learns to put an annotated sentence ahead of an unselected sentence among the abstracts cited for a claim. Both supporting and contradicting evidence count as relevant. The nine input features describe overlap in words, adjacent terms, character trigrams, numbers and capitalized terms. A small logistic regression fits the differences between good and poor candidates. Each training claim has the same total weight. The model file contains the nine coefficients and feature names. [Training code](../scripts/train_passage_ranker.py) · [Runtime code](../newscheck/passage_ranker.py)

The source release has 809 training claims, 300 development claims and 5,183 abstracts. Before fitting, we removed 272 training claims whose cited document IDs or normalized claim wording overlapped with the development split. Of the remaining 537 training claims, 321 had annotated evidence and at least one unselected sentence. Those produced 6,479 evidence/non-evidence sentence pairs. The ranker uses lexical features only. Development rows and annotations stayed out of fitting.

## What the result means

For each development claim, the evaluation supplies all the sentences of its cited abstracts. Baseline and trained model rank exactly the same candidates. A hit means at least one annotated evidence sentence appears in the specified positions. Of the 300 development claims, 188 had at least one annotated sentence. Together these had 2,155 candidate sentences, including 366 annotated as relevant.

| Method | Hit in first position | Hit in first three |
| --- | ---: | ---: |
| Untrained TF-IDF cosine similarity | 101/188 (53.7%) | 154/188 (81.9%) |
| SciFact-trained passage ranker | 102/188 (54.3%) | 155/188 (82.4%) |

At the top three the trained ranker gained 14 claims and lost 13 relative to the baseline, a net gain of one claim. This small difference gives little evidence of an advantage on other topics. The 112 claims without an annotated sentence have no correct answer for this ranking metric. The experiment measures ordering within supplied sources. Finding the right document on the web, recognizing a missing answer, assessing truth, and transferring from scientific abstracts to recent news each require additional tests. [Recorded metrics](../artifacts/passage_metrics.json)

## Reproduce the model

From the project root with the dependencies installed, run:

```sh
python scripts/train_passage_ranker.py
```

The script downloads the official SciFact archive on first use and verifies the archive and input checksums. The three raw JSONL files stay in the ignored `data/raw/scifact/` directory. To compare a rebuild without overwriting the bundled coefficients, pass `--output-dir experiments/passage-rebuild`. All fitting and evaluation run on a CPU. After setup, ranking works offline.

SciFact was introduced by David Wadden, Shanchuan Lin, Kyle Lo, Lucy Lu Wang, Madeleine van Zuylen, Arman Cohan and Hannaneh Hajishirzi in *Fact or Fiction: Verifying Scientific Claims* (EMNLP 2020). The authors release claims and evidence annotations under CC BY 4.0 and identify ODC-By 1.0 for the S2ORC abstract corpus. NewsCheck distributes derived model coefficients and aggregate evaluation results. [Paper](https://aclanthology.org/2020.emnlp-main.609/) · [Data and documentation](https://github.com/allenai/scifact) · [Release licences](https://github.com/allenai/scifact/blob/master/LICENSE.md)
