# FlickBox Churn Copilot

Explore monthly subscriber churn in 2025. Choose an example to query SQLite directly. With a Groq API key, ask “What was November churn?” followed by “Why did it drop?” Expect 10% and a 3 percentage point decrease from October. Tenure contributions describe which groups accounted for the change. They cannot establish why people cancelled.

## Publish

1. Confirm the aggregate data is cleared for publication. Upload app.py, requirements.txt, flickbox.db and README.md at the root of a new GitHub repository. Include .gitignore if using Git.
2. At https://share.streamlit.io/ create an app from the repository. Select app.py and Python 3.12. Deploy. The three examples work without credentials.
3. For custom questions create a key at https://console.groq.com/keys and enter the following in Streamlit app settings under Secrets. Save and restart if needed.

```toml
GROQ_API_KEY = "replace-with-your-key"
```

Never commit a key. Custom questions and the previous month and KPI go to Groq. LangChain formats the prompt and Pydantic validates the model response. Python selects predefined SQL queries and calculates comparisons. History lasts for the Streamlit session. The six requests per minute limit is per session only. Set provider usage limits before public sharing.

4. Enable public viewing and test in a private browser window. Try both typed questions above and reset the conversation before copying the URL into your portfolio.

## Local preview

With Python 3.12 in the project directory run:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```
