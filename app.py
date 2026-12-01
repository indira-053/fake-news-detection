from hashlib import sha256
from html import escape
import json
from pathlib import Path
import re

import streamlit as st

from newscheck.ingest import extract_pdf, extract_url
from newscheck.model import classify
from newscheck.evidence import search_reviews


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
        f'<p class="result-status">Text model prediction</p>'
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
        f'{escape(details)}Use Published fact-checks to look for evidence about a specific claim.</aside>',
        unsafe_allow_html=True,
    )


def article_screen():
    heading("Screen an article", "Compare the wording of an English news article with labelled training examples. "
            "Check individual claims against independent sources before drawing a conclusion.")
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
            try:
                with st.spinner("Applying the saved model…"):
                    result = classify(text)
            except (OSError, ValueError, RuntimeError) as exc:
                st.error(f"Could not run the saved model. {exc}")
            else:
                st.session_state["screening"] = (identity, result)
        previous = st.session_state.get("screening")
        if previous and previous[0] == identity:
            show_result(previous[1])
    show_transfer_note()
    return text


def copy_sentence():
    if st.session_state.get("article_sentence"):
        st.session_state["lookup_claim"] = st.session_state["article_sentence"]


def published_checks(article_text):
    heading("Published fact-checks", "Look up one factual claim in the local AVeriTeC archive. "
            "Compare the wording and context with the published review before applying its findings.")
    if article_text:
        sentences = [line.strip() for line in re.split(r"(?<=[.!?])\s+|\n+", article_text.strip())
                     if len(line.strip().split()) >= 4 and len(line.strip()) <= 1500]
        if sentences:
            st.selectbox("Choose a sentence from the article, or type a claim below",
                         list(dict.fromkeys(sentences)), index=None, placeholder="Choose a sentence…",
                         key="article_sentence", on_change=copy_sentence)
    query = st.text_area("Claim to look up", key="lookup_claim", height=100, max_chars=1500,
                         placeholder="Enter one specific statement you want to check.").strip()
    if st.button("Find published reviews", type="primary", disabled=not query):
        st.session_state.pop("review_search", None)
        with st.spinner("Searching the local archive…"):
            try:
                matches = search_reviews(query)
            except (OSError, ValueError, RuntimeError) as exc:
                st.error(f"Could not search the archive. {exc}")
            else:
                st.session_state["review_search"] = (query, matches)
    search = st.session_state.get("review_search")
    if not search or search[0] != query:
        return
    if not search[1]:
        st.info("No matching review was found in this archive. The claim remains unverified.")
        return
    for review in search[1]:
        with st.container(border=True):
            st.caption(f'{review["match"].capitalize()} · {review["publisher"]}')
            st.markdown(f'<p class="reviewed-claim">{escape(review["claim"])}</p>',
                        unsafe_allow_html=True)
            st.write(f'AVeriTeC labelled this reviewed wording **{review["rating"]}**.')
            if review.get("date"):
                st.caption(f'Estimated claim date · {review["date"]}')
            st.link_button("Read published fact-check ↗", review["url"])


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


def evaluation():
    heading("Model evaluation", "See how the saved classifier performs on articles from its training source "
            "and on a separately sourced collection.")
    test_set = st.radio(
        "Evaluation set", ["Independent articles", "Held-out training-source articles"],
        horizontal=True, label_visibility="collapsed", key="evaluation_set",
    )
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
    subheading("What the dashboard would show")
    coverage = percent(scores["coverage"])
    decided = scores["decided_accuracy"]
    sentence = f"The dashboard issued a likely real or likely fake result for {coverage} of these articles."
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
    heading("How it works", "The dashboard runs a trained text classifier locally. An article URL "
            "requires network access to retrieve its text.")
    subheading("Training")
    st.write("Training starts with English news articles labelled fake or real. "
             "TF-IDF assigns a numerical weight to words and phrases based on how often they occur "
             "in an article and across the training collection. Logistic regression learns which "
             "weights are associated with each label. The vocabulary and classifier are saved together.")
    subheading("Screening a submission")
    st.write("Pasted text, readable PDFs and public article URLs enter the same prediction path. "
             "The saved vocabulary converts the article into the features used during training. "
             "The classifier can score new articles even when their exact text has never appeared in the dataset.")
    subheading("Interpreting a result")
    st.write("Likely real and likely fake describe resemblance to articles with those labels. "
             "Short text, too few recognised words, or a weak model score can lead to an uncertain result. "
             "The model can also be confidently wrong when topics, publishers or writing styles change. "
             "Checking what happened requires evidence about the specific claim.")
    subheading("Finding published fact-checks")
    st.write("A separate search compares one claim with previously reviewed wording in AVeriTeC. "
             "You can read the linked fact-check and compare dates, people and events. "
             "The displayed annotation belongs to the archived claim.")


st.markdown(
    '<header class="newshead"><span class="newsname">NewsCheck</span>'
    '<span class="newsscope">English articles · Local model</span></header>',
    unsafe_allow_html=True,
)
screen_tab, reviews_tab, evaluation_tab, architecture_tab = st.tabs(
    ["Screen article", "Published fact-checks", "Evaluation", "How it works"]
)
with screen_tab:
    article_text = article_screen()
with reviews_tab:
    published_checks(article_text)
with evaluation_tab:
    evaluation()
with architecture_tab:
    architecture()
