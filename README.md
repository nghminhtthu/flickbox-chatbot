# FlickBox Churn Copilot

[**🚀 Try the Live Demo**](https://flickbox-chatbot-8e58sw4rz9ub6dtkguvf9h.streamlit.app/) · [Explore the Code](app.py) · [Run Locally](#run-locally)

FlickBox helps product and growth teams explore subscription churn in plain English. Ask about a monthly KPI, compare two months, or break down a change in churn by subscriber tenure.

**January–December 2025** · 5 KPIs · 3 tenure groups

## Try a Retention Analysis

Open the demo and ask these questions in the same conversation. FlickBox remembers the last month and metric, so you can ask follow-ups without repeating them.

| Ask | What to look for |
| --- | --- |
| What was the churn rate in November? | 10.00% of the opening subscriber base churned. |
| Why did it drop? | The rate fell by 3 percentage points from October. Subscribers in their first 60 days accounted for two-thirds of the decline. |
| How much MRR did we lose that month? | €599.50 in monthly recurring revenue. |

## Where Did November’s Improvement Come From?

October and November both started with 500 active subscribers. That makes the change easy to interpret. **15 fewer subscribers churned in November**, bringing the rate down from 13% to 10%.

| Subscriber tenure | October churned | November churned | Contribution to overall change |
| --- | ---: | ---: | ---: |
| 0–60 days | 20 | 10 | −2.00 pp |
| Over 60 days | 45 | 40 | −1.00 pp |
| Unknown | 0 | 0 | 0.00 pp |
| **Total** | **65** | **50** | **−3.00 pp** |

Each contribution measures the change in a group’s churned subscribers as a share of the **entire opening subscriber base**. For the first group, 10 fewer churned subscribers divided by 500 equals a 2 percentage point reduction in overall churn.

**What I’d investigate next** — The first 60 days account for most of the improvement. I’d compare acquisition channels and onboarding completion across signup cohorts to see whether the mix of new subscribers or their early experience changed. The tenure breakdown alone cannot establish why people cancelled.

## How the Chatbot Works

The language model identifies the requested analysis, month and metric. Python retrieves the figures from SQLite using predefined, parameterized queries. This keeps KPI definitions consistent across different phrasings of the same question.

```mermaid
flowchart TD
    A["Streamlit chat"] --> B["Custom question + previous month and KPI"]
    B --> C["LangChain prompt and GPT-OSS 20B on Groq"]
    C --> D["Pydantic validates the request"]
    D --> E["Python selects the analysis"]
    A -->|Preset example| E
    E --> F[("SQLite monthly KPIs and tenure changes")]
    F --> G["Python formats the answer"]
    G --> H["Streamlit chat history"]
```

The two SQLite tables hold monthly aggregates.

- `monthly_kpis` supports KPI lookups and monthly comparisons.
- `tenure_change` stores each tenure group’s contribution to the change from the previous month.

## KPI Definitions

| Metric | Definition |
| --- | --- |
| Opening subscribers | Subscribers active at the start of the month |
| Churned subscribers | Opening subscribers whose paid access ended during the month |
| Churn rate | Churned subscribers divided by opening subscribers, expressed as a percentage |
| Churn change | Current churn rate minus the previous month’s rate, in percentage points (pp) |
| Churned MRR | Sum of monthly recurring revenue associated with churned subscribers, in euros |

Comparisons cover one KPI at a time. Tenure breakdowns compare consecutive months. January has no prior month in the dataset.

## Tech Stack

| Technology | Purpose |
| --- | --- |
| Python | Business logic and data processing |
| Pandas | Data manipulation and KPI calculations |
| SQLite | Structured data storage and retrieval |
| LangChain | Prompt management and LLM integration |
| Groq | Hosted LLM inference |
| GPT-OSS 20B | Natural language understanding |
| Pydantic | Structured output validation |
| Streamlit | Conversational interface and session memory |
| Streamlit Community Cloud | Application deployment |

## Run Locally

Use Python 3.12. On macOS or Linux, run the following commands.

```bash
git clone https://github.com/nghminhtthu/flickbox-chatbot.git
cd flickbox-chatbot

python3 -m venv .venv
source .venv/bin/activate

python -m pip install -r requirements.txt
python -m streamlit run app.py
```

The three preset examples work without an API key.

To enable free-text questions, create a [Groq API key](https://console.groq.com/keys) and add it to `.streamlit/secrets.toml` locally or to **Secrets** in Streamlit Community Cloud.

```toml
GROQ_API_KEY = "your-key-here"
```

Keep the API key out of version control.

Custom questions go to Groq with the previous month and KPI. Chat history stays in the current Streamlit session. Use **Reset conversation** to clear it.

---

Built by [Thu Nguyen](https://github.com/nghminhtthu)
