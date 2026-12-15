import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Literal

import pandas as pd
import streamlit as st
from langchain_core.prompts import ChatPromptTemplate
from groq import Groq
import os
import time
from pydantic import BaseModel


### 1. Set up Streamlit and remember the conversation
st.title("FlickBox Churn Copilot")

DB_PATH = Path(__file__).resolve().with_name("flickbox.db")

if not DB_PATH.is_file():
    st.error("Put flickbox.db in the same folder as app.py.")
    st.stop()

if "chat_context" not in st.session_state:
    st.session_state.chat_context = {"month": None, "metric": None}

if "messages" not in st.session_state:
    st.session_state.messages = []

chat_context = st.session_state.chat_context


### 2. Read KPI and tenure data from SQLite
def get_monthly_kpis(month):
    with closing(sqlite3.connect(DB_PATH)) as conn:
        return pd.read_sql_query(
            "SELECT * FROM monthly_kpis WHERE month = ?",
            conn,
            params=(month,),
        )


def get_tenure_change(month):
    with closing(sqlite3.connect(DB_PATH)) as conn:
        return pd.read_sql_query(
            "SELECT * FROM tenure_change WHERE month = ?",
            conn,
            params=(month,),
        )


### 3. Tell the router how to interpret questions
class ChurnRequest(BaseModel):
    tool: Literal["get_monthly_kpis", "compare_months", "get_tenure_change", "clarify"]
    month: str | None
    comparison_month: str | None
    metric: Literal[
        "active_subscribers",
        "churned_subscribers",
        "churn_rate",
        "churn_change_pp",
        "churned_mrr_eur",
        "all",
    ] | None


prompt = ChatPromptTemplate.from_messages([
    ("system", """
You interpret questions about FlickBox's 2025 subscriber churn.

Choose a tool:
- get_monthly_kpis for one month's KPIs.
- compare_months for the same KPI across two explicitly named months.
- get_tenure_change for which tenure groups contributed to a month's
  change versus the previous calendar month, including "Why did it drop?".
- clarify when the request is unsupported or required information is missing.

Choose a metric:
- Active subscribers at the start of the month: active_subscribers.
- How many subscribers left: churned_subscribers.
- Churn rate or "What was churn?": churn_rate.
- Change versus the previous month: churn_change_pp.
- Monthly recurring revenue lost to churn: churned_mrr_eur.
- All five KPIs for one month: all.

Return months in YYYY-MM format. If the year is omitted, use 2025.
For compare_months, return both months. Otherwise set comparison_month to null.
For get_tenure_change, set metric to null.
For a follow-up that omits the month or metric, reuse the previous value
when relevant.

Examples:
- "Compare churn rate between January and February" -> compare_months,
  month 2025-01, comparison_month 2025-02, metric churn_rate.
- "What was November churn?" -> get_monthly_kpis, month 2025-11,
  comparison_month null, metric churn_rate.
- "Why did it drop?" with previous month 2025-11 -> get_tenure_change,
  month 2025-11, comparison_month null, metric null.
"""),
    ("human", """
Previous month: {previous_month}
Previous KPI: {previous_metric}
Question: {question}
"""),
])

try:
    key = os.getenv("GROQ_API_KEY") or st.secrets.get("GROQ_API_KEY")
except FileNotFoundError:
    key = None

def route(question):
    messages = prompt.format_messages(question=question,
        previous_month=chat_context["month"], previous_metric=chat_context["metric"])
    schema = ChurnRequest.model_json_schema()
    schema["additionalProperties"] = False
    with Groq(api_key=key, timeout=15, max_retries=0) as client:
        response = client.chat.completions.create(
            model="openai/gpt-oss-20b", temperature=0,
            messages=[{"role":"system","content":messages[0].content},
                      {"role":"user","content":messages[1].content}],
            response_format={"type":"json_schema","json_schema":{
                "name":"churn_request","schema":schema,"strict":True}})
    return ChurnRequest.model_validate_json(response.choices[0].message.content)


### 4. Format the results
available_months = {f"2025-{number:02d}" for number in range(1, 13)}

kpi_formats = {
    "active_subscribers": ("Active subscribers at the start of the month", ",.0f", ""),
    "churned_subscribers": ("Churned subscribers", ",.0f", ""),
    "churn_rate": ("Churn rate", ".2%", ""),
    "churn_change_pp": ("Churn change vs. the previous month", "+.2f", " pp"),
    "churned_mrr_eur": ("Churned MRR", ",.2f", " EUR"),
}

tenure_labels = {
    "new_subscribers_change_pp": "Subscribers in their first 60 days",
    "longer_tenure_change_pp": "Subscribers with over 60 days of paid tenure",
    "unknown_tenure_change_pp": "Subscribers with unknown tenure",
}


def format_kpi(metric, value):
    _, number_format, unit = kpi_formats[metric]
    if pd.isna(value):
        return "Unavailable"
    return f"{value:{number_format}}{unit}"


def compare_monthly_kpi(first_month, second_month, metric):
    first_month, second_month = sorted([first_month, second_month])
    first = get_monthly_kpis(first_month)
    second = get_monthly_kpis(second_month)

    if first.empty or second.empty:
        return "KPI data is missing for at least one of those months."

    first_value = first.iloc[0][metric]
    second_value = second.iloc[0][metric]

    if pd.isna(first_value) or pd.isna(second_value):
        return "That KPI is unavailable for at least one of those months."

    difference = second_value - first_value
    if metric == "churn_rate":
        change = f"{difference * 100:+.2f} percentage points"
    elif metric == "churn_change_pp":
        change = f"{difference:+.2f} percentage points"
    elif metric == "churned_mrr_eur":
        change = f"{difference:+,.2f} EUR"
    else:
        change = f"{difference:+,.0f} subscribers"

    chat_context.update(month=second_month, metric=metric)

    return (
        f"{kpi_formats[metric][0]}\n"
        f"{first_month}: {format_kpi(metric, first_value)}\n"
        f"{second_month}: {format_kpi(metric, second_value)}\n"
        f"Change from {first_month} to {second_month}: {change}"
    )


def explain_tenure_change(month):
    tenure = get_tenure_change(month)
    if tenure.empty or pd.isna(tenure.iloc[0]["total_change_pp"]):
        return f"No previous-month comparison is available for {month}."

    current_period = pd.Period(month, freq="M")
    previous_period = current_period - 1
    current = get_monthly_kpis(month)
    previous = get_monthly_kpis(str(previous_period))

    if current.empty or previous.empty:
        return f"Missing KPI data for the comparison with {month}."

    current_rate = current.iloc[0]["churn_rate"]
    previous_rate = previous.iloc[0]["churn_rate"]
    if pd.isna(current_rate) or pd.isna(previous_rate):
        return f"Churn rate is unavailable for the comparison with {month}."

    row = tenure.iloc[0]
    lines = [
        f"Churn was {previous_rate:.2%} in {previous_period.strftime('%B')} "
        f"and {current_rate:.2%} in {current_period.strftime('%B')}, "
        f"a change of {row['total_change_pp']:+.2f} percentage points."
    ]

    for column, label in tenure_labels.items():
        contribution = row[column]
        if pd.notna(contribution) and abs(contribution) >= 1e-9:
            lines.append(f"{label} contributed {contribution:+.2f} percentage points.")

    return "\n".join(lines)


### 5. Route each question to the right function
def ask_flickbox(question):
    if question in examples:
        request = ChurnRequest(**examples[question])
    else:
        now = time.monotonic()
        recent = [t for t in st.session_state.get("calls", []) if now-t < 60]
        if len(recent) >= 6:
            return "Please wait a minute or try an example."
        st.session_state.calls = recent + [now]
        try:
            request = route(question)
        except Exception:
            return "The AI service could not process this question. Try an example or retry later."
    if request.tool == "get_monthly_kpis" and request.metric is None:
        return "Which KPI would you like to see?"

    if request.tool == "clarify" or request.month is None:
        return "Which month and churn metric would you like to see?"

    month = request.month
    if month not in available_months:
        return "FlickBox data is available from January to December 2025."

    if request.tool == "compare_months":
        other_month = request.comparison_month
        if other_month is None:
            return "Which two months would you like to compare?"
        if other_month not in available_months:
            return "FlickBox data is available from January to December 2025."
        if other_month == month:
            return "Please choose two different months to compare."
        if request.metric not in kpi_formats:
            return "Which single KPI would you like to compare?"
        return compare_monthly_kpi(month, other_month, request.metric)

    if request.tool == "get_tenure_change":
        chat_context["month"] = month
        return explain_tenure_change(month)

    if request.metric is None:
        return "Which KPI would you like to see?"

    result = get_monthly_kpis(month)
    if result.empty:
        return f"No KPI data is available for {month}."

    row = result.iloc[0]
    metrics = list(kpi_formats) if request.metric == "all" else [request.metric]

    lines = [month]
    for metric in metrics:
        label = kpi_formats[metric][0]
        lines.append(f"{label}: {format_kpi(metric, row[metric])}")

    chat_context.update(month=month, metric=request.metric)
    return "\n".join(lines)


### 6. Display chat history and handle new messages
for message in st.session_state.messages:
    st.chat_message(message["role"]).text(message["content"])

examples = {
    "Show all November KPIs": dict(tool="get_monthly_kpis", month="2025-11", comparison_month=None, metric="all"),
    "Compare October and November churn rates": dict(tool="compare_months", month="2025-10", comparison_month="2025-11", metric="churn_rate"),
    "Which tenure groups contributed to November’s drop?": dict(tool="get_tenure_change", month="2025-11", comparison_month=None, metric=None)
}
if st.sidebar.button("Reset conversation"):
    st.session_state.messages = []
    st.session_state.chat_context = {"month": None, "metric": None}
    st.rerun()
st.sidebar.caption("January – December 2025 · Tenure contributions describe the change, not its cause.")
st.caption("Try a question below. Examples query SQLite directly.")
question = None
for example in examples:
    if st.button(example):
        question = example
if key:
    st.caption("Custom questions go to Groq. Avoid personal or confidential information.")
    typed = st.chat_input("Ask about FlickBox churn", max_chars=350)
    question = typed or question
else:
    st.info("Guided demo · Choose one of the three questions above.")

if question:
    st.session_state.messages.append({"role": "user", "content": question})
    st.chat_message("user").text(question)

    with st.chat_message("assistant"):
        with st.spinner("Looking up FlickBox data..."):
            answer = ask_flickbox(question)
        st.text(answer)

    st.session_state.messages.append({"role": "assistant", "content": answer})

    