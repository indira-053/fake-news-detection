# Can a reviewer find the evidence for a claim?

On 2 December 2026 we ran 27 fixed queries through the dashboard’s source-note, archived-review and candidate-document searches. The source note containing the relevant detail ranked first for all nine paraphrases and all nine deliberately altered versions. Both versions received the same **Related sources found** status. A reader still had to compare the detail in the query against the note and its original source.

## What we measured

The local snapshot contained 25 project-written notes from nine primary-source articles, 3,499 archived AVeriTeC records and nine candidate-document excerpts. Before running the diagnostic, we wrote one natural paraphrase per article, identified its target note and specified one detail to change. Each changed version uses the same sentence with that one substitution. We also wrote six queries about details outside the notes and included three controls. We ran the existing retrieval code and made no changes to its rules, model or thresholds in response to the results.

Each query went to `find_source_notes`, `search_reviews` and `find_candidates` with the same defaults as the dashboard. Each can return up to three results. The candidate documents added no matches for these 27 queries. The source search displays at most one passage per document. A target note is a passage that lets a reader check the designated detail. An **exact** result requires matching wording after case, Unicode and whitespace normalization. A **related-only** result has at least one lead and no exact wording match. Ranks below refer to the primary-source results, which the dashboard shows separately from the archived reviews.

| Query group | Queries | Target article first | Target detail note first | Exact wording | Related only | No leads |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Paraphrases of recorded details | 9 | 9 | 9 | 0 | 9 | 0 |
| Same queries with one detail changed | 9 | 9 | 9 | 0 | 9 | 0 |
| Claims about details outside the notes | 6 | — | — | 0 | 3 | 3 |
| Copied source note, copied reviewed claim, altered reviewed claim | 3 | — | — | 2 | 1 | 0 |

## Covered details and changes

| Source | Detail in the paraphrase | Deliberate change |
| --- | --- | --- |
| JICA | Kalena Agrahara to Tavarekere covers 7.5 kilometres | Replaced 7.5 with 21.26, the planned length of the full Pink Line |
| ATP Tour | Zverev lost the Turin title match to Carlos Alcaraz | Named Jannik Sinner as the winner |
| The Booker Prizes | Harrison won the Booker for *The End of Everything* in 2026 | Moved the award to 2024 |
| NASA JPL | The Earth gravity assist was forecast for 3 December 2026 | Changed the forecast date to 9 December |
| WMO | The estimated temperature difference for the first nine months of 2026 was 1.47 °C | Swapped 1.47 for 0.47 |
| Indian Ministry of Railways | The sleeper service linking Bengaluru and Mumbai launched on 1 November 2026 | Changed the launch date to 15 November |
| UNESCO | Craftspeople from 205 municipalities participated in the 2025 textile atlas consultations | Replaced 205 with 305 |
| Python release team | Python 3.15 added the built-in `frozendict` type | Negated the addition |
| Indian Prime Minister’s Office | Narendra Modi opened the Mysuru planetarium | Substituted Rahul Gandhi |

## Where the lookup fell short

- **An adjacent story can look relevant.** The three out-of-scope queries about metro payment cards, a tennis winner’s donation and a Python security-audit budget each returned one primary source. Those passages discuss Pink Line stations, Alcaraz’s titles and Python’s release date respectively. None establishes the queried detail. The archived search returned no lead on any of the six outside-note queries.
- **An absent story can return nothing.** The specific 18-month Ballari Road goods-vehicle ban in Bengaluru returned zero source notes and zero archived reviews. The same happened for the Kochi ferry schedule and Pune bus tyre trial. The diagnostic assigns no truth labels to these statements.
- **A correct first result can come with noise.** Both planetarium queries also retrieved an unrelated climate note. Each retrieved a historical review about the named politician that did not concern the inauguration. Across the 18 paired queries, manual inspection found 18 detail-bearing notes among 20 displayed source notes, and zero detail-bearing reviews among two displayed archived reviews. The notes and reviews appear in separate lists.
- **Copied wording is a control.** Copying the Python release note yielded an exact source match. Copying the archived Sean Connery claim yielded an exact reviewed claim. Changing “refused” to “agreed” in the latter returned the same review as related wording and displayed no assessment for the edited statement.

## What these results establish

These are author-designed examples from a known, small library. They demonstrate how the complete local lookup behaves on recognizable wording, changed details and missing coverage. The changed cases being retrievable is desirable because the passage contains the original detail. Their shared status with the paraphrases shows that retrieval alone cannot tell which version is accurate. No source passage addressed any of the six outside-note details. General headline verification and broad paraphrase performance would require independently selected claims and annotated evidence across more publishers, dates and topics. The separate SciFact development evaluation tests sentence ranking within supplied scientific abstracts. [SciFact protocol and findings](PASSAGE_MODEL.md)

## Reproduce

Run this command from the repository root with the project's dependencies installed.

```sh
python scripts/evaluate_claim_lookup.py
```

The script uses the bundled data and model offline. Pass `--output /path/to/result.json` to keep a separate result. The JSON records per-query source and review leads, target ranks, counts and SHA-256 hashes of the lookup code and artifacts. A suffix such as `#2` means the second passage in the corresponding source record. Exact queries and one-detail substitutions are defined in the script. [Query fixtures and evaluator](../scripts/evaluate_claim_lookup.py) · [Measured results](../artifacts/claim_lookup_metrics.json) · [Primary-source collection](SOURCE_ARTICLES.md) · [Archive provenance](CLAIM_INDEX.md)
