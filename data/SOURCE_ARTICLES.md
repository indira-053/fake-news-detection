# Primary-source articles

NewsCheck includes 25 short, editor-written reference notes from nine public articles published from 9 October to 25 November 2026. Each note links to its original publication. For one note per article, the record also includes a short excerpt in the publisher’s own words. We checked all nine quotations against the original publications on 2 December 2026. [Browse the records](source_articles.json)

## What the collection covers

| Topic | Publisher | Scope of the reference |
| --- | --- | --- |
| Bengaluru metro | JICA, a project financing partner | The first Pink Line section, its stations and the planned length of the full line |
| Tennis | ATP Tour | The winner, set scores and title totals for the 2026 Turin final |
| Literature | The Booker Prizes | The 2026 prize winner, shortlist and setting of the winning novel |
| Space exploration | NASA Jet Propulsion Laboratory | The March 2025 Mars flyby and the Earth flyby NASA forecast for December 2026 |
| Climate | World Meteorological Organization | The interim temperature estimate for January–September 2026 and the sea-level record described at COP31 |
| Indian Railways | Ministry of Railways, Government of India | The Bengaluru–Mumbai sleeper train launch and its two termini |
| Cultural heritage | UNESCO | Artisan participation in Mexico’s textile atlas and its initial catalogue |
| Software | Python Insider | The Python 3.15.0 final release, contribution count and introduction of `frozendict` |
| Science education | Prime Minister’s Office, Government of India | The Mysuru planetarium inauguration and two participating institutions |

## How to read a match

A search result points to a passage a reader can compare with a specific claim. For example, JICA distinguishes the 7.5 km section that opened from the planned 21.26 km Pink Line. A query that swaps those numbers can still retrieve the same article. Reading the passage reveals which length belongs to which section. The same JICA report gives no evidence about a ban on goods vehicles on Ballari Road.

The `excerpt.passage_index` field identifies the editorial note to which each quotation applies, counting from zero. When a matched note concerns a different detail, the API leaves its `quote` field empty. Short excerpts can omit context or cover only one part of a note, so the dashboard links the full publication. NewsCheck also has a separate searchable sample of historical web documents. [Historical candidate sample](CANDIDATE_DOCUMENTS.md)

Coverage is limited to the events and details listed in the file. The collection reflects an intentional selection of English-language publications by event organizers, project participants, public agencies and the Python release team. Each record represents one publisher’s account. A claim outside those accounts remains unresolved. Searching these notes can work offline. Checking for later corrections or events requires reopening the original sources.

## How to reproduce or extend the collection

1. Open the URL recorded for each article. Compare its headline, publisher and displayed publication date with the corresponding JSON fields. Each `id` identifies one article. The `published` field gives the article date, which can differ from the event date.
2. Locate each number, name and event in the linked text. Preserve units, measurement periods and whether the publisher describes a completed event or a forecast. For example, NASA’s 25 November article describes the 3 December flyby in the future tense.
3. To add an event, select a dated, publicly accessible primary source with direct knowledge of that event. Assign a unique ID, link the original article and write two or three brief factual sentences in your own words. Where a short quotation is available, copy a contiguous passage, check the wording against the publication and identify its matching note with `excerpt.passage_index`. Record the check date.
4. Run `python3 -m json.tool data/source_articles.json > /dev/null` from the repository root to check the JSON syntax. Try a paraphrase, a query with one changed detail and an unrelated claim. Inspect both what was retrieved and what the original publisher actually says.

These notes carry no real/fake training labels. They serve as a small reference library. Estimating accuracy on new publishers or events requires independently selected and labelled examples outside the collection.
