"""
AI Workflow Readiness Monitor

A lightweight front door for the trusted-entity-data-mart dbt project.
This is intentionally NOT a full app -- it's a 30-second visual proof of
what the dbt models produce: messy request data -> tested marts -> a
decision view of what's safe to automate and what still needs a human.

Run: streamlit run app.py
Requires: dev.duckdb already built via `dbt build` in this same folder.
"""

import duckdb
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="AI Workflow Readiness Monitor",
    page_icon=None,
    layout="wide",
)

DB_PATH = "dev.duckdb"


@st.cache_data
def load_data():
    con = duckdb.connect(DB_PATH, read_only=True)
    readiness = con.execute("select * from mart_ai_workflow_readiness").df()
    routing_quality = con.execute("select * from mart_ticket_routing_quality").df()
    con.close()
    return readiness, routing_quality


st.title("AI Workflow Readiness Monitor")
st.caption(
    "Front door for the [Trusted Entity Data Mart](https://github.com/Moulisha11/trusted-entity-data-mart) "
    "dbt project. Built on synthetic operational request data — every number below "
    "comes straight out of the dbt marts, not a separate calculation."
)

try:
    readiness_df, routing_df = load_data()
except Exception as e:
    st.error(
        "Could not find dev.duckdb in this folder. Run `dbt build` in the "
        "trusted-entity-data-mart project first, then relaunch this app from "
        "the same directory."
    )
    st.stop()

total_requests = len(readiness_df)
ai_ready_count = int(readiness_df["is_ai_ready"].sum())
ai_ready_pct = round(100 * ai_ready_count / total_requests, 1)

# ---------- 1. Overall AI-ready rate ----------
st.header("1. Overall AI-Ready Rate")
col1, col2, col3 = st.columns(3)
col1.metric("Total requests", f"{total_requests:,}")
col2.metric("AI-ready", f"{ai_ready_count:,}", f"{ai_ready_pct}%")
col3.metric("Needs human review", f"{total_requests - ai_ready_count:,}",
            f"{round(100 - ai_ready_pct, 1)}%")

st.progress(ai_ready_pct / 100)
st.caption(
    f"**{ai_ready_pct}%** of requests in this dataset have no data-quality reason "
    "to block automated routing. The rest are flagged for at least one of the "
    "reasons below."
)

st.divider()

# ---------- 2. Top reasons requests need human review ----------
st.header("2. Top Reasons Requests Need Human Review")

flag_cols = {
    "flag_location_issue": "Location issue (missing or mismatched)",
    "flag_account_ambiguity": "Account identity ambiguity (possible duplicate entity)",
    "flag_ambiguous_request_text": "Ambiguous request phrasing",
    "flag_possible_duplicate": "Possible duplicate request",
}

flag_counts = (
    readiness_df[list(flag_cols.keys())]
    .sum()
    .rename(index=flag_cols)
    .sort_values(ascending=False)
)
flag_pct = (flag_counts / total_requests * 100).round(1)

flag_summary = pd.DataFrame({
    "Reason": flag_counts.index,
    "Requests flagged": flag_counts.values.astype(int),
    "% of all requests": flag_pct.values,
})

left, right = st.columns([3, 2])
with left:
    st.dataframe(
        flag_summary,
        hide_index=True,
        use_container_width=True,
        column_config={
            "Reason": st.column_config.TextColumn("Reason", width="large"),
        },
    )
with right:
    # Horizontal bar chart: long flag-reason labels get room to display
    # in full instead of being truncated on a vertical chart's x-axis.
    st.bar_chart(
        flag_summary.set_index("Reason")["% of all requests"],
        horizontal=True,
    )

st.divider()

# ---------- 3. Routing quality by request type ----------
st.header("3. Routing Quality by Request Type")
st.dataframe(
    routing_df.rename(columns={
        "request_type": "Request type",
        "total_requests": "Total",
        "ai_ready_requests": "AI-ready",
        "pct_ai_ready": "% AI-ready",
        "flagged_location_issue": "Location issue",
        "flagged_account_ambiguity": "Account ambiguity",
        "flagged_ambiguous_text": "Ambiguous text",
        "flagged_possible_duplicate": "Duplicate",
    }),
    hide_index=True,
    use_container_width=True,
)
st.bar_chart(routing_df.set_index("request_type")["pct_ai_ready"])

st.divider()

# ---------- 4. Sample flagged requests with explanation ----------
st.header("4. Sample Flagged Requests")
st.caption("A random sample of requests that were NOT marked AI-ready, with the specific reason(s) why.")

flagged_sample = (
    readiness_df[~readiness_df["is_ai_ready"]]
    [["request_id", "request_type", "status", "review_reasons"]]
    .rename(columns={
        "request_id": "Request ID",
        "request_type": "Type",
        "status": "Status",
        "review_reasons": "Why it needs review",
    })
    .sample(n=min(10, (~readiness_df["is_ai_ready"]).sum()), random_state=7)
    .reset_index(drop=True)
)
st.dataframe(flagged_sample, hide_index=True, use_container_width=True)

st.divider()
st.caption(
    "All data here is synthetic, generated with a fixed random seed for "
    "reproducibility. Full project, dbt models, and data quality tests: "
    "[github.com/Moulisha11/trusted-entity-data-mart](https://github.com/Moulisha11/trusted-entity-data-mart)"
)
