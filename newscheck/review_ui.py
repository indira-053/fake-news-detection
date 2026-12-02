"""Streamlit controls for comparing a passage and recording a human review."""

from hashlib import sha256
from html import escape
import json
import sqlite3
from urllib.parse import urlsplit

import streamlit as st

from newscheck.ingest import extract_url
from newscheck.reviews import DECISIONS, save_review, saved_reviews
from newscheck.sources import article_sentences
from newscheck.stance import compare_passage, stance_available


def source_link(label, url):
    st.markdown(
        f'<a href="{escape(url, quote=True)}" target="_blank" rel="noopener noreferrer">'
        f'{escape(label)} ↗</a>', unsafe_allow_html=True,
    )


def quotation(text):
    st.markdown(f'<blockquote>{escape(text)}</blockquote>', unsafe_allow_html=True)


def token(text):
    return sha256(text.encode("utf-8")).hexdigest()[:20]


def add_external_passage(prefix):
    added = st.session_state.setdefault(prefix + "_added", [])
    if not st.checkbox("Add a passage from another public source", key=prefix + "_external"):
        return added
    url = st.text_input("Source document URL", key=prefix + "_url",
                        help="Choose a document that addresses the claim directly.").strip()
    if st.button("Read source document", key=prefix + "_read", disabled=not url):
        st.session_state.pop(prefix + "_fetched", None)
        try:
            with st.spinner("Reading the source…"):
                options = article_sentences(extract_url(url))
            if not options:
                raise ValueError("No selectable passages were found in this document.")
            st.session_state[prefix + "_fetched"] = (url, options)
        except (OSError, ValueError) as exc:
            st.warning(str(exc))
    source = st.session_state.get(prefix + "_fetched")
    if source and source[0] == url:
        key = prefix + token(url)
        passage = st.selectbox("Passage from the source", source[1], key=key + "_external_quote")
        day = st.date_input("Publication date shown by the publisher (optional)", value=None,
                            key=key + "_date")
        if st.button("Add this passage", key=key + "_add"):
            item = {"text": passage, "url": url, "publisher": urlsplit(url).hostname,
                    "published": day.isoformat() if day else "", "origin": "Fetched source document"}
            added = [c for c in added if (c["url"], c["text"]) != (url, passage)] + [item]
            st.session_state[prefix + "_added"] = added
            st.success("Passage available to cite below.")
    return added


def passage_comparison(claim, options, prefix):
    ids = list(options)
    selected = st.selectbox("Passage to inspect", ids, format_func=lambda i: options[i]["label"],
                            key=prefix + "_inspect")
    item = options[selected]
    quotation(item["text"])
    st.caption(f'{item["origin"]} · {item["publisher"]} · {item["published"] or "Publication date unavailable"}')
    source_link("Open cited document", item["url"])
    if not stance_available():
        st.caption("To enable local model suggestions, run `.venv/bin/python scripts/setup_stance.py` in the project folder.")
        return
    if st.button("Ask model about this passage", key=prefix + "_compare"):
        try:
            with st.spinner("Comparing the claim and this passage…"):
                suggestion = compare_passage(claim, item["text"])
            st.session_state[prefix + "_suggestion"] = (selected, suggestion)
        except (RuntimeError, ValueError, OSError) as exc:
            st.warning(str(exc))
            st.session_state.pop(prefix + "_suggestion", None)
    previous = st.session_state.get(prefix + "_suggestion")
    if previous and previous[0] == selected:
        st.info(f"Model suggestion for this passage · {previous[1]}")
        st.caption("Check the people, dates, units and negation yourself before recording a decision.")


def review_panel(claim, citations, scope):
    prefix = scope + "_" + token(claim)
    with st.expander("Review this claim and save a decision"):
        st.write("Read the source passage alongside the selected claim. Record the conclusion you can justify.")
        quotation(claim)
        external = add_external_passage(prefix)
        options = {}
        for item in [*citations, *external]:
            key = token(item["url"] + "\n" + item["text"])
            options[key] = {**item, "label": f'{item["publisher"]} · {item["text"][:80]}'}
        if options:
            passage_comparison(claim, options, prefix)
        else:
            st.caption("You can add a source document above or record that there is insufficient evidence.")
        with st.form(prefix + "_form"):
            verdict = st.selectbox("Your decision", DECISIONS, index=None,
                                   placeholder="Choose a decision", key=prefix + "_decision")
            chosen = st.multiselect("Passages cited in your decision", list(options),
                                    format_func=lambda i: options[i]["label"], key=prefix + "_cited")
            reason = st.text_area("Why did you reach this decision?", max_chars=4000,
                                  key=prefix + "_reason")
            submitted = st.form_submit_button("Save reviewer decision")
        if submitted:
            try:
                save_review(claim, verdict, reason, [
                    {k: v for k, v in options[i].items() if k != "label"} for i in chosen
                ])
            except ValueError as exc:
                st.warning(str(exc))
            except (OSError, sqlite3.Error):
                st.error("The review could not be saved to this computer.")
            else:
                st.success("Decision saved. Open Saved reviews to see or export it.")


def review_log():
    try:
        records = saved_reviews()
    except (OSError, sqlite3.Error):
        st.error("The local review file could not be opened.")
        return
    if not records:
        st.info("Saved decisions will appear here after you review a claim.")
        return
    by_id = {item["id"]: item for item in records}
    def describe(i):
        r = by_id[i]
        return f'{r["saved_utc"][:10]} · {r["reviewer_decision"]} · {r["claim"][:90]}'
    selected = st.selectbox("Saved decision", list(by_id), format_func=describe)
    r = by_id[selected]
    quotation(r["claim"])
    st.write(f'**Reviewer decision** · {r["reviewer_decision"]}')
    st.text(r["reason"])
    st.caption(f'Recorded at {r["saved_utc"]}')
    for item in r["citations"]:
        quotation(item["text"])
        st.caption(f'{item["origin"]} · {item["published"] or "Publication date unavailable"}')
        source_link(item["publisher"], item["url"])
    st.download_button("Export saved reviews (JSON)", json.dumps(records, indent=2, ensure_ascii=False),
                       file_name="newscheck-reviews.json", mime="application/json", on_click="ignore")
