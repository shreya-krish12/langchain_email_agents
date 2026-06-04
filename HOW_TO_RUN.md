# How to Run This Project

A step-by-step guide to set up and run the Supply-Chain Email Classifier.

---

## 1. Prerequisites

- **Python 3.10+** installed
  ```bash
  python --version      # or:  py --version   (Windows)
  ```
- A **Google Gemini API key** (free) — needed for the LLM. Get one at
  [aistudio.google.com/app/apikey](https://aistudio.google.com/app/apikey).
- *(Optional)* A **Gmail account** if you want to fetch real emails.

---

## 2. Install dependencies

From the project root:

```bash
pip install -r requirements.txt
```

> On Windows, if `python`/`pip` aren't found, use `py -m pip install -r requirements.txt`.

---

## 3. Configure your `.env`

Copy the template and fill it in:

```bash
# macOS / Linux
cp .env.example .env

# Windows (PowerShell)
Copy-Item .env.example .env
```

Open `.env` and set your keys:

```
LLM_PROVIDER=google
LLM_MODEL=gemini-2.5-flash

GOOGLE_API_KEY=your_gemini_api_key_here

# Optional — only needed for "Fetch from Gmail"
IMAP_USER=
IMAP_APP_PASSWORD=
```

### Gmail setup (optional)

1. Enable **2-Step Verification**: [myaccount.google.com/security](https://myaccount.google.com/security)
2. Create an **App Password**: [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords)
   - App = *Mail*, Device = *Other* → name it anything
3. Put your email in `IMAP_USER` and the 16-character code in `IMAP_APP_PASSWORD`
   (use the regular Gmail password will **not** work — it must be an App Password).

---

## 4. Run the tests (no API key needed)

The full test suite runs offline with fake LLMs — a good way to confirm setup works:

```bash
pytest -q
# 24 passed
```

> Windows: `py -m pytest -q`

---

## 5. Run the Streamlit demo (visual UI)

```bash
streamlit run demo/app.py
```

> Windows: `py -m streamlit run demo/app.py`

Then open **http://localhost:8501** in your browser.

In the app you can:
- **Sample email** — pick one of 10 built-in supply-chain emails
- **Type your own** — paste any subject / body / thread context
- **Fetch from Gmail** — pull your most recent inbox messages (needs Gmail config)

Click **Run pipeline** to see both chains' output. The Run button is disabled until
`GOOGLE_API_KEY` is set in `.env`.

---

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `python` not found (Windows) | Use `py` instead of `python` |
| `No module named streamlit` | Run `pip install -r requirements.txt` again |
| Run button greyed out | Add `GOOGLE_API_KEY` to `.env` |
| Streamlit asks for email on first launch | Add `--server.headless true`, or just press Enter |
| Gmail fetch fails | Make sure you used an **App Password**, not your normal password |

---

## Where things live

| Path | What it is |
|---|---|
| `app/` | All application code (models, chains, extractors, API, Gmail ingest) |
| `demo/app.py` | The Streamlit UI |
| `tests/test_chains.py` | 24 offline tests |
| `fixtures/sample_emails.json` | 10 sample emails |
| `docs/CONTEXT.md` | **Full build notes — phase-by-phase explanation of how everything was built** |
| `docs/INPUT_FORMAT.md` | How production email JSON maps to the chain input |
| `README.md` | Project overview, design decisions, and the shared order-state design note |
