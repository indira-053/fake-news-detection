from hashlib import sha256
from html import escape
import json
from pathlib import Path

import streamlit as st

from newscheck.ingest import extract_pdf, extract_url
from newscheck.model import classify
from newscheck.evidence import search_reviews
from newscheck.sources import article_sentences, find_source_notes
from newscheck.candidates import find_candidates
from newscheck.review_ui import quotation, review_log, review_panel, source_link


ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title="NewsCheck · Article screening", layout="centered")
st.markdown(
    """
    <style>
    :root { --ink:#20352c; --muted:#526358; --green:#285f4b; --line:#ced6cd; }
    [data-testid="stAppViewContainer"] { background:#faf9f5; }
    [data-testid="stMainBlockContainer"] {
        max-width:57rem; padding:2.2rem 2rem 4rem;
    }
    [data-testid="stHeader"] { background:transparent; }
    .newshead { display:flex; align-items:baseline; justify-content:space-between;
        gap:1rem; padding:.7rem 0 .85rem; border-top:4px solid var(--ink);
        border-bottom:1px solid var(--line); }
    .newsname { font-family:"Instrument Serif",Georgia,serif; font-size:2.15rem;
        font-weight:700; line-height:1; letter-spacing:-.075em; color:var(--ink); }
    .newsscope { color:var(--muted); font-size:.85rem; }
    .page-title { font-family:"Instrument Serif",Georgia,serif; color:var(--ink);
        font-weight:normal; line-height:1.12; letter-spacing:-.045em;
        margin:1.55rem 0 .5rem; padding:0; font-size:clamp(2.15rem,5.6vw,3.2rem); }
    .page-description { color:var(--muted); line-height:1.55; margin:.1rem 0 1.05rem; }
    [data-testid="stTabs"] [role="tablist"] { gap:1.55rem; }
    [data-testid="stTabs"] [role="tab"] { padding:0 .05rem .25rem; }
    [data-testid="stTabs"] [role="tab"] p { font-size:.94rem; font-weight:600; }
    [data-testid="stTextArea"] textarea { line-height:1.6; background:#fffefa; }
    .st-key-article_source [role="radiogroup"] { gap:.25rem 1.1rem; background:#f0f2eb;
        border:1px solid var(--line); border-radius:.4rem; padding:.45rem .75rem; }
    .result { border:1px solid var(--line); border-left:4px solid var(--accent);
        background:var(--tint); border-radius:.4rem; padding:1.1rem 1.3rem; margin:.75rem 0 .15rem; }
    .result-status { color:var(--accent); margin:0; font-size:.81rem; font-weight:650; }
    .result h3 { color:var(--ink); font-family:"Instrument Serif",Georgia,serif;
        font-size:2.1rem; letter-spacing:-.045em; line-height:1.15; margin:.19rem 0 .35rem; padding:0; }
    .result p { color:var(--ink); line-height:1.5; }
    .result p:last-child { margin-bottom:0; }
    .transfer-note { background:#f2efe4; border:1px solid #d8d0b7; border-radius:.35rem;
        padding:.8rem 1rem; line-height:1.48; color:#51462d; font-size:.92rem; }
    .transfer-note strong { display:block; color:#47391b; margin-bottom:.13rem; }
    .reviewed-claim { border-left:3px solid var(--line); padding:.2rem 0 .2rem .8rem;
        margin:.15rem 0 .7rem; font-family:Georgia,serif; font-size:1.13rem; line-height:1.48; }
    .reading { font-family:"Instrument Serif",Georgia,serif; color:var(--ink);
        font-size:1.52rem; font-weight:normal; letter-spacing:-.035em; padding:0; margin:.9rem 0 .35rem; }
    .figure-row { display:grid; grid-template-columns:repeat(3,minmax(0,1fr));
        border-block:1px solid var(--line); margin:.9rem 0 .5rem; padding:.85rem 0; }
    .figure-item { padding:.15rem .8rem; border-left:1px solid var(--line); }
    .figure-item:first-child { padding-left:0; border-left:0; }
    .figure-name { display:block; color:var(--muted); font-size:.83rem; }
    .figure-value { display:block; color:var(--ink); font-family:Georgia,serif;
        font-size:clamp(1.25rem,4vw,1.9rem); line-height:1.4; }
    .metrics-table { width:100%; border-collapse:collapse; margin:.5rem 0; }
    .metrics-table th,.metrics-table td { padding:.45rem .6rem; border-bottom:1px solid var(--line);
        font-variant-numeric:tabular-nums; text-align:right; }
    .metrics-table th { color:var(--muted); font-size:.83rem; font-weight:600; }
    .metrics-table th:first-child,.metrics-table td:first-child { text-align:left; padding-left:0; }
    @media (max-width:600px) {
        [data-testid="stMainBlockContainer"] { padding:2.5rem 1rem; }
        [data-testid="stTabs"] [role="tablist"] { gap:.75rem; }
        .newsname {font-size:1.9rem;} .newsscope {font-size:.76rem;}
        .metrics-table th,.metrics-table td {padding:.38rem .24rem;}
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def heading(title, description):
    st.markdown(
        f'<h1 class="page-title">{escape(title)}</h1>'
        f'<p class="page-description">{escape(description)}</p>',
        unsafe_allow_html=True,
    )


def subheading(title):
    st.markdown(f'<h3 class="reading">{escape(title)}</h3>', unsafe_allow_html=True)


def uploaded_or_linked_text(source):
    is_url = source == "Article URL"
    if is_url:
        url = st.text_input("Public article URL", placeholder="https://example.com/article").strip()
        source_id = url
    else:
        uploaded = st.file_uploader("News article PDF", type=["pdf"], key="article_file",
                                    help="Upload a PDF with selectable text, up to 10 MB and 50 pages.")
        source_id = sha256(uploaded.getbuffer()).hexdigest() if uploaded else ""

    namespace = "url" if is_url else "pdf"
    loaded = f"{namespace}_loaded"
    preview = f"{namespace}_preview"
    if st.button("Extract article text", disabled=not source_id, key=f"{namespace}_load"):
        st.session_state.pop(loaded, None)
        with st.spinner("Reading the article…"):
            try:
                extracted = extract_url(url) if is_url else extract_pdf(uploaded.getvalue())
            except ValueError as exc:
                st.error(str(exc))
            else:
                if extracted.strip():
                    st.session_state[loaded] = (source_id, extracted)
                    st.session_state[preview] = extracted
                else:
                    st.warning("No readable article text was found. You can paste the article instead.")

    last_load = st.session_state.get(loaded)
    if not source_id or not last_load or last_load[0] != source_id:
        return ""
    if preview not in st.session_state:
        st.session_state[preview] = last_load[1]
    return st.text_area(
        "Article text preview", key=preview, height=265,
        help="You can remove page menus, headers, or unrelated text before screening.",
    )


def show_result(result):
    label = result["label"]
    accent, tint = {
        "Likely real": ("#275c47", "#eef4ec"),
        "Likely fake": ("#854337", "#f8efea"),
        "Uncertain": ("#795d25", "#f7f1e4"),
    }[label]
    st.markdown(
        f'<section class="result" style="--accent:{accent};--tint:{tint};">'
        f'<p class="result-status">ISOT wording prediction</p>'
        f'<h3>{escape(label)}</h3><p>{escape(result["explanation"])}</p></section>',
        unsafe_allow_html=True,
    )
    features = result.get("features", [])
    if features and label != "Uncertain":
        st.caption("Terms influencing this prediction · " + " · ".join(features))


def show_transfer_note():
    external = read_report("external_metrics.json")
    if not external:
        return
    details = (f"On {external['evaluated']:,} independently sourced articles, the model’s binary "
               f"prediction agreed with the reference label {percent(external['accuracy'])} of the time. ")
    if external["decided_accuracy"] is not None:
        details += (f"Among articles receiving a likely real or likely fake result, agreement was "
                    f"{percent(external['decided_accuracy'])}. ")
    st.markdown(
        '<aside class="transfer-note"><strong>Limited reliability on other publishers</strong>'
        f'{escape(details)}The score describes article wording.</aside>',
        unsafe_allow_html=True,
    )


def article_screen():
    heading("Screen an article", "Submit an English article, then select a statement to check against dated sources and published reviews.")
    source = st.radio(
        "Article source", ["Paste text", "Article URL", "Upload PDF"],
        horizontal=True, key="article_source",
    )
    if source == "Paste text":
        text = st.text_area(
            "Article text", height=245, key="pasted_article",
            max_chars=200_000,
            placeholder="Paste the headline and article body here…",
        )
    else:
        text = uploaded_or_linked_text(source)

    if text.strip():
        st.caption(f"{len(text.split()):,} words in the submitted text")
    if text.strip() or source == "Paste text":
        identity = (source, sha256(text.encode("utf-8")).hexdigest())
        if st.button("Screen article", type="primary", disabled=not text.strip()):
            st.session_state.pop("screening", None)
            st.session_state["submitted_article"] = identity
            try:
                with st.spinner("Applying the saved model…"):
                    result = classify(text)
            except (OSError, ValueError, RuntimeError) as exc:
                st.warning(f"The wording model is unavailable. You can still check a statement. {exc}")
            else:
                st.session_state["screening"] = (identity, result)
        if st.session_state.get("submitted_article") == identity:
            sentences = article_sentences(text)
            if sentences:
                selected = st.selectbox("Statement to check", sentences, key="screened_statement",
                                        help="Results apply only to the selected statement.")
                show_claim_evidence(selected, "article")
            else:
                st.info("Open Check a claim to enter a single statement in your own words.")
            previous = st.session_state.get("screening")
            if previous and previous[0] == identity:
                with st.expander("Experimental article wording score"):
                    show_result(previous[1])
                    show_transfer_note()
    return text


def show_claim_evidence(query, scope):
    warnings = []
    try:
        notes = find_source_notes(query)
    except (OSError, ValueError, RuntimeError):
        notes = []
        warnings.append("The primary-source collection is unavailable.")
    try:
        reviews = search_reviews(query)
    except (OSError, ValueError, RuntimeError):
        reviews = []
        warnings.append("The published review archive is unavailable.")
    try:
        candidates = find_candidates(query)
    except (OSError, ValueError, RuntimeError):
        candidates = []
        warnings.append("The reference document collection is unavailable.")
    for warning in warnings:
        st.warning(warning)

    exact_reviews = [r for r in reviews if r["match"] == "same wording"]
    if any(r.get("ratings_disagree") for r in exact_reviews):
        status = "Archived assessments differ"
        detail = "Reviewers recorded different assessments for this wording. Read their sources and check the context."
    elif exact_reviews:
        status = "Published review of this wording"
        detail = "Check the original claim, context and date before applying the archived assessment."
    elif any(n["exact"] for n in notes):
        status = "Matches a dated source note"
        detail = "The statement matches a project-written summary. Open the original document to read it in context."
    elif notes or reviews or candidates:
        status = "Related sources found"
        detail = "This statement is unverified. Compare the people, dates, numbers and meaning with the sources below."
    elif warnings:
        status = "Evidence search incomplete"
        detail = "Try again when all evidence collections are available."
    else:
        status = "Insufficient evidence"
        detail = "These local collections returned no close match. This statement remains unresolved."
    st.markdown(
        '<section class="result" style="--accent:#4e685c;--tint:#f0f4ed;">'
        f'<p class="result-status">Claim evidence</p><h3>{status}</h3><p>{detail}</p></section>',
        unsafe_allow_html=True,
    )
    citations = []
    for note in notes:
        article = note["article"]
        with st.container(border=True):
            st.caption(f'Primary source · {article["publisher"]} · {article["published"]}')
            st.write(f'**{article["title"]}**')
            st.caption("Project summary of the linked document")
            st.write(note["passage"])
            if note.get("quote"):
                st.caption("Excerpt from the publisher")
                quotation(note["quote"])
                citations.append({"url": article["url"], "publisher": article["publisher"],
                                  "published": article["published"], "text": note["quote"],
                                  "origin": "Primary-source excerpt"})
            source_link("Read original source", article["url"])

    for review in reviews:
        with st.container(border=True):
            st.caption(f'{review["match"].capitalize()} · {review["publisher"]}')
            st.markdown(f'<p class="reviewed-claim">{escape(review["claim"])}</p>', unsafe_allow_html=True)
            if review["match"] == "same wording":
                st.write(f'Archived assessment for this wording: **{review["rating"]}**.')
            if review.get("date"):
                st.caption(f'Estimated claim date · {review["date"]}')
            source_link("Read published fact-check", review["url"])
            links = review.get("research_links", [])
            if links:
                with st.expander("Sources cited for the archived claim"):
                    for link in links:
                        source_link(f'{link["question"]} · {link["publisher"]}', link["url"])
    if candidates:
        with st.expander("Passages from the AVeriTeC document collection", expanded=not (notes or reviews)):
            for item in candidates:
                st.caption(f'{item["publisher"]} · {item["published"] or "Publication date unavailable"}')
                quotation(item["passage"])
                source_link(item["title"], item["url"])
                citations.append({"url": item["url"], "publisher": item["publisher"],
                                  "published": item["published"], "text": item["passage"],
                                  "origin": "AVeriTeC candidate document"})
    review_panel(query, citations, scope)


def copy_sentence():
    if st.session_state.get("article_sentence"):
        st.session_state["lookup_claim"] = st.session_state["article_sentence"]


def published_checks(article_text):
    heading("Check a claim", "Search a local collection of dated primary sources and the AVeriTeC archive of published reviews.")
    if article_text:
        sentences = article_sentences(article_text)
        if sentences:
            st.selectbox("Choose a sentence from the article, or type a claim below",
                         sentences, index=None, placeholder="Choose a sentence…",
                         key="article_sentence", on_change=copy_sentence)
    query = st.text_area("Claim to look up", key="lookup_claim", height=100, max_chars=1500,
                         placeholder="Enter one specific statement you want to check.").strip()
    if st.button("Find evidence", type="primary", disabled=not query):
        st.session_state["requested_claim"] = query
    if query and st.session_state.get("requested_claim") == query:
        show_claim_evidence(query, "claim")


def read_report(name):
    path = ROOT / "artifacts" / name
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def percent(value):
    return "—" if value is None else f"{value:.1%}"


def figures(items):
    html = "".join(
        f'<div class="figure-item"><span class="figure-name">{escape(name)}</span>'
        f'<span class="figure-value">{escape(value)}</span></div>' for name, value in items
    )
    st.markdown(f'<div class="figure-row">{html}</div>', unsafe_allow_html=True)


def metrics_table(headers, rows):
    head = "".join(f'<th scope="col">{escape(label)}</th>' for label in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{escape(str(cell))}</td>" for cell in row) + "</tr>"
        for row in rows
    )
    st.markdown(f'<table class="metrics-table"><thead><tr>{head}</tr></thead>'
                f'<tbody>{body}</tbody></table>', unsafe_allow_html=True)


def evidence_evaluation():
    report = read_report("passage_metrics.json")
    if not report:
        st.info("The evidence ranking report is unavailable.")
        return
    subheading("Finding an annotated evidence sentence")
    st.write("For each scientific claim, we ranked all sentences in the abstracts supplied for that claim. "
             "A hit means a sentence marked as evidence by the dataset appears in the first three suggestions.")
    eligible = report["dev_with_rationale"]
    metrics_table(["Ranking method", "Evidence ranked first", "Evidence in first three"],
                  [[name, f'{report[key]["top1_hits"]} / {eligible}', f'{report[key]["top3_hits"]} / {eligible}']
                   for name, key in [("TF-IDF similarity", "tfidf_cosine"), ("Trained ranker", "trained_ranker")]])
    st.caption(f'The SciFact development split includes {report["official_dev"]} claims. '
               f'{report["dev_without_rationale"]} had no annotated evidence sentence and were excluded. '
               'The test supplies the relevant documents. Accuracy on recent news and factual verdicts requires a separate test.')
    diagnostic = read_report("claim_lookup_metrics.json")
    if diagnostic:
        with st.expander("How did the dashboard handle news claims?"):
            groups = diagnostic["counts"]
            st.write("We wrote queries about nine dated articles, changed details in those queries, "
                     "and asked about details absent from the notes. Each query ran through the local evidence collections.")
            metrics_table(["Query type", "Queries", "Exact wording", "Related only", "No leads"], [
                [label, groups[key]["queries"], groups[key]["exact_wording"], groups[key]["related_only"],
                 groups[key]["no_leads"]]
                for label, key in [("Paraphrase", "paraphrase"), ("Changed detail", "changed_detail"),
                                   ("Outside the notes", "outside_notes"), ("Wording controls", "control")]
            ])
            correct = groups["paraphrase"]["target_note_at_1"]
            st.caption(f'The expected note ranked first for {correct} of {groups["paraphrase"]["queries"]} paraphrases. '
                       'A lead can also appear when the source covers only the topic. '
                       'The team wrote these examples with knowledge of the collection. '
                       'A blind test on new events is still needed.')


def extension_evaluation():
    report = read_report("article_extension_metrics.json")
    if not report:
        st.info("The additional training experiment report is unavailable.")
        return
    subheading("Does another article collection help?")
    st.write("We compared the deployed ISOT model with two models trained under matched settings. "
             "The two-source model used ISOT and Michigan FakeNewsAMT. The third source added coverage of Syrian war reporting from FA-KES.")
    rows = []
    for dataset, scores in report["evaluations"].items():
        rows.append([dataset, scores["total"], percent(scores["baseline"]["accuracy"]),
                     percent(scores["two_source"]["accuracy"]), percent(scores["three_source"]["accuracy"])])
    metrics_table(["Collection", "Articles", "ISOT", "Two sources", "Three sources"], rows)
    st.caption("Forced binary accuracy. Compare the two- and three-source columns to isolate the added dataset. "
               "Performance varies across publishers and topics. The original classifier remains an optional wording experiment.")


def verification_evaluation():
    report = read_report("verification_metrics.json")
    if not report:
        st.info("The passage verification report is unavailable.")
        return
    subheading("Can the model read the evidence correctly?")
    vitamin = report["vitaminc"]
    st.write("For each VitaminC claim, the model saw one passage that supported it and another that contradicted it. "
             "Both answers had to be right to pass a pair.")
    figures([("Pairs tested", str(vitamin["pairs"])),
             ("Both answers correct", str(vitamin["both_correct"])),
             ("Same answer to both", str(vitamin["same_output"]))])
    local = report["later_news"]
    subheading("Checking later news from other publishers")
    st.write("This team-designed pilot retrieves a passage from a fixed library, then applies the optional comparison model. "
             "A cited answer counts as correct only when the decision and the source match the expected evidence.")
    figures([("Claims tested", str(local["total"])),
             ("Firm answers issued", str(local["decisive"])),
             ("Correct with citation", str(local["correct_with_citation"]))])
    st.caption(f'Coverage was {percent(local["coverage"])}. Agreement among issued answers with the expected citation was '
               f'{percent(local["cited_precision"])}. A blind review by independent readers is a separate evaluation.')


def evaluation():
    heading("Model evaluation", "Inspect the article classifiers and the separate model that ranks evidence passages.")
    test_set = st.radio(
        "Evaluation set", ["Independent articles", "Held-out training-source articles", "Added training data", "Evidence ranking", "Passage verification"],
        horizontal=True, label_visibility="collapsed", key="evaluation_set",
    )
    if test_set == "Evidence ranking":
        return evidence_evaluation()
    if test_set == "Added training data":
        return extension_evaluation()
    if test_set == "Passage verification":
        return verification_evaluation()
    independent = test_set == "Independent articles"
    report = read_report("external_metrics.json" if independent else "metrics.json")
    if report is None:
        st.info("The evaluation file for this collection is unavailable.")
        return
    if independent:
        scores = report
        n = int(report["evaluated"])
        by_class = report["per_class"]
        subheading(report["dataset"])
        st.write(report["label_note"])
        st.caption(report["scope"])
        if report.get("source_url"):
            st.link_button("View evaluation source ↗", report["source_url"])
    else:
        scores = report["test"]
        sizes = report["split_sizes"]
        n = int(sizes["test"])
        by_class = scores["class_metrics"]
        subheading("ISOT news articles")
        st.write(f"The team used {sizes['train']:,} articles for training, "
                 f"{sizes['validation']:,} for validation, and {n:,} for this held-out test. "
                 "The test articles come from the same collection as the training examples.")

    figures([("Articles evaluated", f"{n:,}"), ("Accuracy", percent(scores["accuracy"])),
             ("Macro F1", f"{scores['macro_f1']:.3f}")])
    st.caption("Accuracy counts correct binary predictions over all evaluated articles. "
               "Macro F1 averages the fake and real class F1 scores equally.")
    if independent:
        counts = report["class_counts"]
        majority = max(counts, key=counts.get)
        st.write(f"Always choosing the more common label (“{majority}”) would yield "
                 f"{percent(report['majority_class_accuracy'])} accuracy on this collection.")
    subheading("When the wording model issues a label")
    coverage = percent(scores["coverage"])
    decided = scores["decided_accuracy"]
    sentence = f"The wording model issued a likely real or likely fake result for {coverage} of these articles."
    if decided is not None:
        sentence += f" Of those results, {percent(decided)} agreed with the dataset label."
    st.write(sentence + " The remaining articles received an uncertain result.")

    subheading("Where the classifier made mistakes")
    matrix = scores["confusion_matrix"]
    metrics_table(
        ["Dataset label", "Predicted fake", "Predicted real"],
        [["Fake", f"{matrix[0][0]:,}", f"{matrix[0][1]:,}"],
         ["Real", f"{matrix[1][0]:,}", f"{matrix[1][1]:,}"]],
    )
    st.caption("These counts use the model’s binary prediction for every evaluated article, "
               "including articles the dashboard would mark uncertain.")
    with st.expander("Precision, recall and F1 by class"):
        metrics_table(
            ["Class", "Precision", "Recall", "F1", "Articles"],
            [[key.capitalize(), percent(item["precision"]), percent(item["recall"]),
              f'{item.get("f1", item.get("f1-score")):.3f}', f'{int(item["support"]):,}']
             for key, item in by_class.items() if key in {"fake", "real"}],
        )
        st.caption("Precision asks how often a predicted label was correct. Recall asks how many "
                   "of the articles with that label the classifier found.")
    if independent and report["examples"]:
        with st.expander("Read examples of incorrect predictions"):
            for item in report["examples"]:
                st.text(item["title"])
                st.caption(f'{item["publisher"]} · Dataset rating: {item["rating"]}'
                           f' · Model result: {item["model_label"]}')
    if independent:
        with st.expander("Did training on a second collection help?"):
            st.write("We fitted a second classifier with equal training weight for ISOT and Michigan FakeNewsAMT. "
                     "Its settings were chosen on validation articles before scoring either collection below.")
            runs = [read_report("multisource/buzzfeed-webis_metrics.json"),
                    read_report("multisource/celebrity_metrics.json")]
            metrics_table(["Test collection", "Articles", "Accuracy", "Macro F1"],
                          [[run["dataset"], f'{run["evaluated"]:,}', percent(run["accuracy"]),
                            f'{run["macro_f1"]:.3f}'] for run in runs if run])
            st.caption("The Celebrity collection was reserved for evaluation. "
                       "Results on unfamiliar articles remained weak. The screening demo keeps the original baseline.")
    if not independent:
        comparison = read_report("comparison.json")
        if comparison:
            subheading("Model comparison")
            st.write(f"Each classifier predicted a binary label for the same "
                     f"{comparison['test_count']:,} held-out articles. The dashboard runs "
                     f"{comparison['deployed_model'].lower()} with an uncertainty threshold.")
            metrics_table(["Model", "Accuracy", "Macro F1"],
                          [[row["name"], percent(row["accuracy"]), f'{row["macro_f1"]:.3f}']
                           for row in comparison["models"]])
            st.caption(f'The four-model vote tied on {comparison["ensemble_ties"]:,} articles. '
                       'Ties received the fake label in this experiment.')


def architecture():
    heading("How it works",
            "The dashboard runs locally. Article URLs and links to original documents need internet access.")
    st.markdown(
        """
| Stage | What happens | Output |
| --- | --- | --- |
| Train the wording baseline | Train TF-IDF and logistic regression on ISOT, and choose a cutoff on a separate validation split. | Saved article model |
| Test additional training data | Compare models trained with Michigan FakeNewsAMT and FA-KES on the same test articles. | Errors, accuracy and coverage by collection |
| Train the passage ranker | Use annotated SciFact evidence sentences to learn which lexical features help rank passages. | Saved relevance weights and a development-set comparison |
| Choose a statement | Paste text, extract a public URL or digital PDF, and select a sentence. A claim can also be entered directly. | One claim with a defined scope |
| Retrieve evidence | Rank relevant project-written primary-source notes and search reviewed wording in AVeriTeC. | Dated notes, original documents, reviews and their research links |
| Inspect a passage | Read an excerpt from the publisher, a candidate reference document, or a public source URL. Optionally compare the selected passage with the claim using a pretrained MiniLM model. | A cited passage and an optional reading suggestion |
| Record a decision | Review the source and record the passages and details that justify the decision. | A saved local decision that can be exported |
"""
    )
    st.caption("The screening label describes patterns in the article’s wording. A published fact-check "
               "provides evidence for the specific claim its author examined.")
    with st.expander("Compare last week’s demo with the major project"):
        comparison = (ROOT / "docs" / "DEMO_COMPARISON.md").read_text(encoding="utf-8")
        st.markdown(comparison.partition("\n")[2])


st.markdown(
    '<header class="newshead"><span class="newsname">NewsCheck</span>'
    '<span class="newsscope">English articles · Local model</span></header>',
    unsafe_allow_html=True,
)
screen_tab, reviews_tab, saved_tab, evaluation_tab, architecture_tab = st.tabs(
    ["Screen article", "Check a claim", "Saved reviews", "Evaluation", "How it works"]
)
with screen_tab:
    article_text = article_screen()
with reviews_tab:
    published_checks(article_text)
with saved_tab:
    heading("Saved reviews", "Decisions recorded on this computer, with the reasoning and cited passages.")
    review_log()
with evaluation_tab:
    evaluation()
with architecture_tab:
    architecture()
