"""EU call screener for CLIC Innovation.

    uv run streamlit run app.py
"""

from datetime import date

import streamlit as st

from calls import load_calls, refresh_calls
from score import load_scores, score_calls
from themes import THEMES

st.set_page_config(page_title="EU call screener", layout="wide")


@st.cache_data
def load():
    return load_calls(), load_scores()


def weights_from(raw):
    """Slider values of the selected themes as shares that add up to 1."""
    total = sum(raw.values())
    return {k: (v / total if total else 1 / len(raw)) for k, v in raw.items()}


def money(amount):
    if not amount:
        return "not stated"
    return f"€{amount / 1e6:.1f}M" if amount >= 1e6 else f"€{amount:,.0f}"


def deadline_of(call, today):
    upcoming = [d for d in call["deadlines"] if d >= today]
    return (upcoming or call["deadlines"] or ["not set"])[0 if upcoming else -1]


calls, scores = load()
today = str(date.today())

# --- Controls ---------------------------------------------------------------------------
with st.sidebar:
    st.header("Themes and weights")
    raw = {}
    for key, theme in THEMES.items():
        on = st.checkbox(theme["label"], value=True, key=f"on_{key}")
        value = st.slider(
            theme["label"], 0, 100, theme["default_weight"], step=5,
            key=f"w_{key}", disabled=not on, label_visibility="collapsed",
        )
        if on:
            raw[key] = value
    if not raw:
        st.warning("Select at least one theme.")
        st.stop()
    weights = weights_from(raw)
    st.caption("Counts as: " + " · ".join(f"{THEMES[k]['label']} {w:.0%}" for k, w in weights.items()))

    st.divider()
    threshold = st.slider(
        "A call is relevant when a selected theme scores at least", 0, 100, 50, step=5,
        help="Relevance is judged per theme, so a strong single-theme call is not lost "
             "when that theme has a small weight. The weights decide the order.",
    )
    st.divider()
    if st.button("Refresh from the EU portal", help="Fetch calls and judge the new ones"):
        with st.spinner("Fetching calls from the Funding & Tenders API"):
            fresh = refresh_calls()
        bar = st.progress(0.0, "Judging new calls")
        _, failed = score_calls(fresh, on_progress=lambda done, total: bar.progress(done / total))
        st.cache_data.clear()
        if failed:
            st.warning(f"{failed} calls could not be judged; refresh again to retry them.")
        st.rerun()

# --- Ranking ----------------------------------------------------------------------------
st.title("EU funding calls for CLIC Innovation")
view = st.segmented_control(
    "Calls", ["Open and upcoming", "Past 12 months"], default="Open and upcoming",
    label_visibility="collapsed",
) or "Open and upcoming"
past = view == "Past 12 months"

in_view = [c for c in calls if (c["status"] == "closed") == past]
judged = [c for c in in_view if c["id"] in scores]
rows = []
for call in judged:
    themes = scores[call["id"]]["themes"]
    parts = {k: weights[k] * themes[k]["score"] for k in weights}
    if max(themes[k]["score"] for k in weights) < threshold:
        continue
    lead = max(parts, key=parts.get)
    rows.append({
        "call": call,
        "score": round(sum(parts.values())),
        "matched": [k for k in weights if themes[k]["score"] >= threshold],
        "why": f"{THEMES[lead]['label']}: {themes[lead]['reason']}",
    })
rows.sort(key=lambda r: (-r["score"], deadline_of(r["call"], today)))

if not calls:
    st.info("No calls loaded yet. Use **Refresh from the EU portal** in the sidebar.")
    st.stop()

# --- Overview ---------------------------------------------------------------------------
left, right = st.columns([2, 3])
with left:
    a, b = st.columns(2)
    a.metric("Calls checked", len(judged))
    b.metric("Relevant", len(rows))
    if len(judged) < len(in_view):
        st.caption(f"{len(in_view) - len(judged)} calls in this view are not judged yet.")
with right:
    st.caption("Relevant calls per theme")
    st.bar_chart(
        {THEMES[k]["label"]: sum(k in r["matched"] for r in rows) for k in weights},
        horizontal=True, height=40 + 40 * len(weights),
    )

if not rows:
    st.info("No call reaches the relevance threshold for the selected themes.")
    st.stop()

# --- Shortlist --------------------------------------------------------------------------
st.subheader("Shortlist")
st.caption("Select a row to read the detail below.")
table = [
    {
        "#": rank,
        "Score": r["score"],
        "Call": r["call"]["title"],
        "Deadline": deadline_of(r["call"], today),
        "Status": r["call"]["status"],
        "Themes": ", ".join(THEMES[k]["label"] for k in r["matched"]),
        "Why it matches": r["why"],
        "Link": r["call"]["url"],
    }
    for rank, r in enumerate(rows, 1)
]
picked = st.dataframe(
    table, hide_index=True, height=420, on_select="rerun", selection_mode="single-row",
    column_config={
        "#": st.column_config.NumberColumn(width=40),
        "Score": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%d", width=90),
        "Call": st.column_config.TextColumn(width=280),
        "Themes": st.column_config.TextColumn(width=140),
        "Why it matches": st.column_config.TextColumn(width=520),
        "Link": st.column_config.LinkColumn(display_text="Open call", width=90),
    },
)

# --- Detail -----------------------------------------------------------------------------
selected = picked.selection.rows
row = rows[selected[0] if selected else 0]
call, judgement = row["call"], scores[row["call"]["id"]]

st.divider()
st.subheader(call["title"])
st.caption(" · ".join(filter(None, [
    call["id"], call["call_title"], call["action_type"], call["status"],
    f"opens {call['opens']}" if call["status"] == "forthcoming" and call["opens"] else "",
    "deadline " + ", ".join(call["deadlines"]) if call["deadlines"] else "",
])))
st.write(judgement["summary"])
st.link_button("Open the original call", call["url"])

budget = call["budget"] or {}
a, b, c = st.columns(3)
a.metric("Budget for this topic", money(budget.get("total")))
b.metric("Expected grants", budget.get("expected_grants") or "not stated")
low, high = budget.get("min_per_project"), budget.get("max_per_project")
c.metric("Funding per project", money(high) if low == high else f"{money(low)} to {money(high)}")

st.markdown("**Match by theme**")
for key in weights:
    theme = judgement["themes"][key]
    with st.container(border=True):
        head, body = st.columns([1, 4])
        head.metric(THEMES[key]["label"], theme["score"], help=f"Counts {weights[key]:.0%} in the ranking")
        body.write(theme["reason"])
        if theme["quote"]:
            body.markdown(f"> {theme['quote']}")
            body.caption("Quoted from the call text")

with st.expander("Full call text"):
    st.text(call["text"])
