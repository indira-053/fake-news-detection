# Historical candidate documents

NewsCheck searches nine short excerpts from the FEVER 7 AVeriTeC **training knowledge store**. The documents cover Indian railways, astronomy and motorsport. A reader can inspect the original document address, the source wording and the publication date when established. The index pools the nine documents, so a query can retrieve any of them. Its search function reads the descriptive title and excerpt. The stored record numbers are only for tracing the source. [Bundled sample](candidate_documents.json) · [Retrieval code](../newscheck/candidates.py)

These are candidate web documents that were returned during dataset construction. We selected readable passages from nine different URLs in three training files. We excluded records categorized as gold evidence, provenance or answers, and copied no question, verdict or overall justification. The set includes background documents that address a different question from the original fact-check. A relevant result can still be insufficient for the user's particular claim.

## What the files contain

| Training knowledge-store member | Selected documents |
| --- | --- |
| 127.json | Invest India on food freight and the history of an electric railway, and the Ministry of Railways on station amenities |
| 278.json | NASA on Messier 10, the Kuiper Belt and the Ophiuchus galaxy cluster |
| 530.json | ESPN reporting a NASCAR statement, and two Hendrick Motorsports announcements about Cup Series sponsorship and drivers |

Titles in the sample are short descriptions written for retrieval. Each passage is a contiguous excerpt of at most 25 words from the specified URL's archived text. A blank date means the original publication day has not been verified. Archived wording can differ from today's version or come from a link that has since moved. Discovery in the historical collection does not establish that a page existed by a specific claim date. [Original training archive](https://huggingface.co/chenxwh/AVeriTeC/blob/2ca9dee23a2a6fa64c5bd918e0cd28ed0aa09031/data_store/knowledge_store/train/train_0_999.zip)

## Reproduce the selection

Run the following in the project environment. It verifies the raw SHA-256 for each selected member and checks that each excerpt is present in the stated web document. The verifier uses HTTP byte ranges to read about 23 MB of compressed data from the 20.7 GB ZIP. It keeps the selected members in memory one at a time. The dashboard uses the bundled excerpts offline.

```sh
python scripts/verify_candidate_sources.py
```

If you already have the three extracted members, pass `--members-dir /path/to/members`. In the JSON manifest both `record_index` and `segment_index` count from zero. The short provenance string shown in the UI counts records from one.

Michael Schlichtkrull, Zhijiang Guo and Andreas Vlachos released AVeriTeC under Creative Commons Attribution–NonCommercial 4.0. This educational adaptation selects excerpts, adds descriptive titles and dates where available, and derives a local search index. Source publishers retain their rights to the linked material. [Dataset and attribution](https://fever.ai/dataset/averitec.html) · [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)
