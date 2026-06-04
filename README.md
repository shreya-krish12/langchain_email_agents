# Supply-Chain Email Classifier

Two composable LangChain chains that classify operational supply-chain emails,
extract style reference IDs, and recommend the next action — with a FastAPI
endpoint, a Streamlit demo, and live Gmail ingest.

---

## How it works

```
EmailInput (subject, body, thread_context)
         │
         ▼
┌─────────────────────────────────────┐
│  Chain 1 — Classify + Extract       │
│                                     │
│  prompt → LLM (structured output)   │
│         → validate_ids()            │  ← anti-hallucination gate
│                                     │
│  out: category, extracted_ids,      │
│       confidence                    │
└──────────────────┬──────────────────┘
                   │  ClassificationResult
                   ▼
┌─────────────────────────────────────┐
│  Chain 2 — Recommend Action         │
│                                     │
│  _ACTION_MAP[category]              │  ← deterministic lookup
│  prompt → LLM → summary sentence    │  ← LLM writes one line
│                                     │
│  out: recommended_action,           │
│       priority, summary             │
└─────────────────────────────────────┘
         │
         ▼
    ActionResult
```

---

## Project structure

```
app/
  models.py          Pydantic v2 schemas — EmailInput, ClassificationResult, ActionResult
  extractors.py      Regex ID extractor + validate_ids() anti-hallucination gate
  chains.py          build_chain1(), build_chain2(), build_pipeline()
  llm.py             get_llm() — reads LLM_PROVIDER / LLM_MODEL from .env
  gmail_ingest.py    fetch_recent_emails() — IMAP fetch, MIME parse, signature strip
 
demo/
  app.py             Streamlit single-page demo
tests/
  test_chains.py     24 offline tests
fixtures/
  sample_emails.json 10 sample supply-chain emails
docs/
  INPUT_FORMAT.md    How production email JSON maps to EmailInput
  CONTEXT.md         Phase-by-phase build notes
```

---

## Setup

### 1. Clone and install

```bash
pip install -r requirements.txt
```

### 2. Configure `.env`

```bash
cp .env.example .env
```

Edit `.env`:

```
LLM_PROVIDER=google
LLM_MODEL=gemini-2.0-flash

# https://aistudio.google.com/app/apikey
GOOGLE_API_KEY=your_key_here

# Gmail IMAP (optional — only needed for live email fetch)
IMAP_USER=you@gmail.com
IMAP_APP_PASSWORD=xxxx_xxxx_xxxx_xxxx
```

**Gmail one-time setup:** Google Account → Security → 2-Step Verification (enable) →
[App Passwords](https://myaccount.google.com/apppasswords) → create one for "Mail" →
paste the 16-character code as `IMAP_APP_PASSWORD`.

---

## Run tests

```bash
pytest -q
# 24 tests, zero network calls, ~0.6 s
```

---

## Run the Streamlit demo

```bash
streamlit run demo/app.py
# → http://localhost:8501
```

Pick a sample email, type your own, or fetch real Gmail messages — then click **Run**
to see Chain 1 and Chain 2 output side by side.

---


### Sample response

```json
{
  "chain1": {
    "category": "SAMPLING",
    "extracted_ids": ["RI15104"],
    "confidence": 0.95
  },
  "chain2": {
    "recommended_action": "CREATE_SAMPLE_TASK",
    "priority": "HIGH",
    "summary": "Buyer requested mockup sample for style RI15104."
  }
}
```

---








### How do we test without calling the API?

`build_chain1(classifier=...)` and `build_chain2(summarizer=...)` accept optional
`RunnableLambda` fakes. Tests inject canned `ClassificationResult` objects and
summary strings — same interface as the real LLM, zero API calls, instant.

```python
fake = RunnableLambda(lambda _: ClassificationResult(
    category=EmailCategory.SAMPLING, extracted_ids=["RI15104"], confidence=0.95
))
chain1 = build_chain1(classifier=fake)
result = chain1.invoke(email)   # no network
```

---



### Problem

Multiple agents (classifier, costing reviewer, PO processor) interact with the same
order over time. Without coordination they silently overwrite each other's updates.

### Minimal state schema

```python
OrderState:
    order_id    str          # unique identifier
    buyer_ref   str          # buyer's PO / style reference
    vendor_ref  str          # factory / vendor reference
    style_refs  list[str]    # RI*/ST-* IDs involved in this order
    status      enum         # NEW → SAMPLING → COSTING → PO → IN_PRODUCTION → CLOSED
    owner       str          # which agent or user currently holds the order
    version     int          # incremented on every save (optimistic lock key)
    updated_at  datetime     # last write timestamp
    history     list[Entry]  # append-only: {timestamp, agent, change}
```


### Append-only history

Every successful save appends `{timestamp, agent, change}` to `history`.
This is a complete audit trail: you can replay who changed what and when,
without a separate audit table or event log.

### Fields worth saving for future flows

From the techpack and email thread artifacts, these fields have value beyond today's
chains and should be persisted in `OrderState` when they become available:

| Field | Source | Future use |
|---|---|---|
| `style_refs` | Chain 1 extraction | Link to tech-pack, costing sheet, sample tracker |
| `buyer_ref` / `vendor_ref` | Email `from`/`to`, PO subject line | Route emails to the right agent automatically |
| `status` | Updated by each agent after it acts | Drive the next step without human triage |
| `owner` | Set when an agent claims the order | Prevent two agents acting simultaneously |
| `fabric_code`, `target_fob`, `crd` | Techpack / costing email body | Feed costing and production-planning agents |
| `sample_type` | Sampling emails (proto/mockup/OLX) | Route to the correct sample-room workflow |
| `shipment_mode`, `vessel_details` | PO / pre-booking emails | Trigger forwarding and customs agent |

The rule: if a field appears in more than one email type or will be needed by a downstream
agent, save it now. Fields that are read-only references (e.g. AWB number once the shipment
has sailed) are appended to `history` rather than updating the main record.
