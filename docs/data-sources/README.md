# External data sources used in NewsCheck

ISOT trained the dashboard’s whole-article classifier. SciFact trained the model that ranks passages. AVeriTeC supplies published fact-checks and historical source documents that a reviewer can look up.

The nine recent dashboard sources contributed 25 project-written notes and one publisher excerpt each. The later-news evaluation used three additional publications to build nine test claims. The final three rows record examples submitted manually from outside the dashboard’s built-in collection.

| Role in the project | Dataset, publisher or model | How we used it | Original source |
| --- | --- | --- | --- |
| Article model training | ISOT | The article classifier learned from 24,318 English articles. We reserved 6,075 for validation and 7,594 for testing. Last week’s demo used the same original fake and real article files. | [University of Victoria](https://onlineacademiccommunity.uvic.ca/isot/2022/11/27/fake-news-detection-datasets/) |
| Passage model training | SciFact | We used 321 scientific claims to create 6,479 comparisons between evidence and other sentences. These trained the model that ranks passages for a claim. | [Allen Institute for AI](https://github.com/allenai/scifact) |
| Searchable fact-check archive | AVeriTeC | The dashboard searches 3,499 previously reviewed claim records. Of these, 3,392 have research links, totalling 8,434 question–source references. The nine historical document rows below come from its separate candidate-document collection. | [Official dataset](https://fever.ai/dataset/averitec.html) |
| Additional training experiment | Michigan FakeNewsAMT | We added 384 articles from this collection to ISOT and reserved 96 for validation to test whether a second dataset helped. | [University of Michigan](https://web.eecs.umich.edu/~mihalcea/downloads.html#FakeNews) |
| Additional training experiment | FA-KES | We added 363 Syrian-war articles to the ISOT and Michigan experiment. Accuracy improved on reserved FA-KES publishers and fell on two external collections. The dashboard uses the original ISOT classifier. | [Authors’ release](https://zenodo.org/records/2607278) |
| Article model test | BuzzFeed–Webis Fake News Corpus 2016 | We evaluated 1,206 articles from other publishers. The ISOT model matched 21.4% of reference labels when required to choose real or fake. | [Dataset release](https://zenodo.org/records/1239675) |
| Article model test | Michigan Celebrity | We held out all 500 celebrity-news articles to test the classifier on entertainment reporting. | [University of Michigan](https://web.eecs.umich.edu/~mihalcea/downloads.html#FakeNews) |
| Passage comparison test | VitaminC | We tested 200 pairs. Each pair used the same claim with one supporting and one contradicting passage. MiniLM judged both passages correctly in 13 pairs. | [Authors’ dataset](https://huggingface.co/datasets/tals/vitaminc) |
| Pretrained model | MiniLM | We downloaded cross-encoder/nli-MiniLM2-L6-H768. It powers the optional button that compares a claim with one passage and runs locally after setup. | [Model card](https://huggingface.co/cross-encoder/nli-MiniLM2-L6-H768) |
| Dashboard source | Japan International Cooperation Agency | Opened section of Bengaluru’s Pink Line and the planned length of the full line. | [2026-11-13](https://www.jica.go.jp/english/overseas/india/information/press/2026/1587234_70871.html) |
| Dashboard source | ATP Tour | Result of the ATP Finals singles title match in Turin. | [2026-11-22](https://www.nittoatpfinals.com/en/news/alcaraz-zverev-nitto-atp-finals-2026-sunday) |
| Dashboard source | The Booker Prizes | M. John Harrison’s Booker Prize win. | [2026-11-09](https://thebookerprizes.com/the-booker-library/features/everything-you-need-to-know-about-the-end-of-everything-booker-prize-2026-winner) |
| Dashboard source | NASA Jet Propulsion Laboratory | Europa Clipper’s planned Earth flyby and gravity assist. | [2026-11-25](https://www.jpl.nasa.gov/news/nasas-europa-clipper-zooming-by-earth-on-way-to-jupiters-icy-moon/) |
| Dashboard source | World Meteorological Organization | Climate observations and their reporting period. | [2026-11-09](https://public.wmo.int/resources/publication-series/state-of-climate-update-cop/state-of-climate-update-cop31) |
| Dashboard source | Ministry of Railways, Government of India | Bengaluru–Mumbai Vande Bharat sleeper service. | [2026-11-01](https://www.pib.gov.in/PressReleseDetailm.aspx?PRID=2331297&lang=2&reg=48) |
| Dashboard source | UNESCO | Artisans’ contributions to Mexico’s Textile Art Atlas. | [2026-11-20](https://www.unesco.org/en/articles/mexico-launches-textile-art-atlas-created-artisans) |
| Dashboard source | Python Insider | Python 3.15.0 release and language features. | [2026-10-09](https://blog.python.org/2026/10/python-3150-final-is-here/) |
| Dashboard source | Prime Minister’s Office, Government of India | Inauguration of the COSMOS planetarium in Mysuru. | [2026-11-13](https://www.pmindia.gov.in/en/news_updates/pm-inaugurates-cosmos-mysuru-planetarium-indias-first-led-dome-planetarium-in-mysuru-karnataka/) |
| Historical source in AVeriTeC | Invest India | Rail freight and emergency food transport. | [2020-05-05](https://www.investindia.gov.in/siru/indian-railways-vs-covid-19-case-study) |
| Historical source in AVeriTeC | Invest India | First electric train in India. | [2019-07-05](https://www.investindia.gov.in/team-india-blogs/interesting-facts-about-indian-railways) |
| Historical source in AVeriTeC | Ministry of Railways, Government of India | Passenger amenities at Indian railway stations. | [2018-03-14](https://pib.gov.in/newsite/PrintRelease.aspx?relid=177442) |
| Historical source in AVeriTeC | NASA | The Messier 10 globular cluster. | [2017-10-19](https://science.nasa.gov/mission/hubble/science/explore-the-night-sky/hubble-messier-catalog/messier-10/) |
| Historical source in AVeriTeC | NASA | Frozen materials in the Kuiper Belt. | [2017-11-14](https://science.nasa.gov/solar-system/kuiper-belt/facts/) |
| Historical source in AVeriTeC | NASA | An eruption in the Ophiuchus galaxy cluster. | [2020-02-27](https://www.nasa.gov/image-article/ophiuchus-galaxy-cluster/) |
| Historical source in AVeriTeC | ESPN | NASCAR's statement about flags at its events. | [2020-06-10](https://www.espn.com/racing/nascar/story/_/id/29293767/nascar-bans-confederate-flags-racetracks) |
| Historical source in AVeriTeC | Hendrick Motorsports | Drive to End Hunger sponsorship of Kasey Kahne. | [2016-04-20](https://www.hendrickmotorsports.com/news/articles/65145/drive-to-end-hunger-extends-relationship-joins-forces-with-kahne) |
| Historical source in AVeriTeC | Hendrick Motorsports | Bowman and the No. 88 Chevrolet Camaro. | [2018-01-30](https://www.hendrickmotorsports.com/news/articles/88343/valvoline-extends-partnership-becomes-a-primary-sponsor-of-bowman) |
| Later-news evaluation | European Central Bank | October euro-area statistics on household lending. | [2026-11-26](https://www.ecb.europa.eu/press/stats/md/html/ecb.md2610~4bad1d63b5.en.html) |
| Later-news evaluation | International Cricket Council | England’s margin of victory in the fourth Sydney T20 international. | [2026-11-30](https://www.icc-cricket.com/news/top-ranking-confirmed-as-england-celebrate-series-triumph) |
| Later-news evaluation | Ofcom | Number of UK homes with access to gigabit broadband. | [2026-12-01](https://www.ofcom.org.uk/phones-and-broadband/coverage-and-speeds/nine-in-10-homes-can-now-get-gigabit-broadband) |
| Manual dashboard example | Chester Zoo | The birth of a greater one-horned rhino provided a wildlife example. | [Zoo announcement](https://www.chesterzoo.org/news/greater-one-horned-rhino-born-at-chester-zoo) |
| Manual dashboard example | World Athletics | The 2026 awards took place in Monaco. We changed the city to Tokyo to make a deliberately false test sentence. | [Awards announcement](https://worldathletics.org/awards/news/dos-santos-russell-2026-world-athletes-of-the-year) |
| Manual dashboard example | Victoria and Albert Museum | The London exhibition about Byzantine and Ottoman Istanbul provided an arts example. | [Exhibition page](https://www.vam.ac.uk/exhibitions/constantinople-to-istanbul-one-city-two-empires) |

When someone submits a public URL, the dashboard fetches that page for the current session. Its built-in source libraries are stored locally.

The project records how we selected the data and measured performance. [Article training comparison](../../data/ARTICLE_EXPERIMENT.md) · [Passage ranking](../../data/PASSAGE_MODEL.md) · [Claim archive](../../data/CLAIM_INDEX.md) · [Recent sources](../../data/SOURCE_ARTICLES.md) · [Historical sources](../../data/CANDIDATE_DOCUMENTS.md) · [Verification tests](../../data/VERIFICATION_EVALUATION.md)
