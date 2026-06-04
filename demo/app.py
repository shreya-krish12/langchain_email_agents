"""Streamlit demo — classify supply-chain emails with the two LangChain chains."""

import json
import os
import sys
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

# Allow imports from the project root regardless of how streamlit is launched.
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

load_dotenv(ROOT / ".env")

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Email Classifier",
    page_icon="◐",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Theme / CSS — refined colourful glassmorphism
# ---------------------------------------------------------------------------
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Geist:wght@400;500;600;700&family=Geist+Mono:wght@400;500&display=swap');

    :root {
        --ink:        #1d2025;
        --ink-soft:   #545a63;
        --ink-faint:  #8a909a;
        --line:       rgba(29,32,37,0.09);
        --line-soft:  rgba(29,32,37,0.05);
        --glass:      rgba(255,255,255,0.58);
        --glass-2:    rgba(255,255,255,0.72);
        --glass-edge: rgba(255,255,255,0.85);

        --violet: #7c6cf0;
        --teal:   #19a7a0;
        --amber:  #e0962f;
        --rose:   #e0607a;
        --slate:  #6b7785;
    }

    /* ---- Ambient gradient mesh background ---- */
    .stApp {
        background:
            radial-gradient(720px 520px at 8% -8%,  rgba(124,108,240,0.20), transparent 60%),
            radial-gradient(680px 480px at 100% 4%, rgba(25,167,160,0.18), transparent 58%),
            radial-gradient(640px 560px at 82% 100%, rgba(224,150,47,0.14), transparent 60%),
            radial-gradient(560px 480px at 0% 92%,  rgba(224,96,122,0.12), transparent 60%),
            linear-gradient(180deg, #f5f4fb 0%, #eef2f3 100%);
        background-attachment: fixed;
        font-family: 'Geist', -apple-system, sans-serif;
        color: var(--ink);
    }
    html, body, [class*="css"] { font-family: 'Geist', -apple-system, sans-serif; }
    code, .mono { font-family: 'Geist Mono', monospace; }

    #MainMenu, footer { visibility: hidden; }
    [data-testid="stHeader"] { background: transparent; }
    .block-container { padding-top: 2.6rem; padding-bottom: 4rem; max-width: 960px; }

    @keyframes rise { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: none; } }

    /* ---- Glass primitive ---- */
    .glass {
        background: var(--glass);
        backdrop-filter: blur(22px) saturate(160%);
        -webkit-backdrop-filter: blur(22px) saturate(160%);
        border: 1px solid var(--glass-edge);
        box-shadow:
            0 1px 1px rgba(0,0,0,0.02),
            0 10px 34px rgba(40,40,80,0.07),
            inset 0 1px 0 rgba(255,255,255,0.5);
        border-radius: 20px;
    }

    /* ---- Masthead ---- */
    .mast { padding: 6px 4px 0; margin-bottom: 28px; animation: rise 0.5s ease both; }
    .mast .eyebrow {
        display: inline-flex; align-items: center; gap: 8px;
        font-size: 0.7rem; font-weight: 600; letter-spacing: 0.16em;
        text-transform: uppercase; color: var(--ink-faint); margin-bottom: 14px;
        padding: 5px 12px; border-radius: 999px;
        background: rgba(255,255,255,0.5); border: 1px solid var(--line);
    }
    .mast .eyebrow .spark {
        width: 7px; height: 7px; border-radius: 50%;
        background: linear-gradient(135deg, var(--violet), var(--teal));
    }
    .mast h1 {
        font-size: 2.3rem; font-weight: 700; line-height: 1.08;
        letter-spacing: -0.03em; margin: 0; color: var(--ink);
    }
    .mast h1 .grad {
        background: linear-gradient(110deg, var(--violet), var(--teal) 70%);
        -webkit-background-clip: text; -webkit-text-fill-color: transparent;
    }
    .mast p {
        margin: 14px 0 0; color: var(--ink-soft); font-size: 0.97rem;
        max-width: 580px; line-height: 1.6;
    }
    .flow {
        display: inline-flex; align-items: center; gap: 8px; flex-wrap: wrap;
        margin-top: 22px;
    }
    .flow .node {
        padding: 6px 14px; border-radius: 999px; font-size: 0.78rem; font-weight: 500;
        background: var(--glass-2); border: 1px solid var(--glass-edge);
        color: var(--ink-soft);
        box-shadow: 0 2px 8px rgba(40,40,80,0.05);
    }
    .flow .node.lead { color: var(--violet); border-color: rgba(124,108,240,0.3); background: rgba(124,108,240,0.07); }
    .flow .arr { color: var(--ink-faint); font-size: 0.9rem; }

    /* ---- Section eyebrow ---- */
    .sec {
        font-size: 0.7rem; font-weight: 600; letter-spacing: 0.15em;
        text-transform: uppercase; color: var(--ink-faint);
        margin: 30px 0 14px; display: flex; align-items: center; gap: 12px;
    }
    .sec .badge {
        width: 20px; height: 20px; border-radius: 6px; display: inline-flex;
        align-items: center; justify-content: center; font-size: 0.68rem; color: #fff;
        background: linear-gradient(135deg, var(--violet), var(--teal));
        box-shadow: 0 2px 6px rgba(124,108,240,0.3);
    }
    .sec::after { content: ""; flex: 1; height: 1px;
        background: linear-gradient(90deg, var(--line), transparent); }

    /* ---- Panels ---- */
    .panel { padding: 24px 26px; animation: rise 0.45s ease both; position: relative; overflow: hidden; }
    .panel::before {
        content: ""; position: absolute; top: 0; left: 0; right: 0; height: 3px;
    }
    .panel.c1::before { background: linear-gradient(90deg, var(--violet), rgba(124,108,240,0)); }
    .panel.c2::before { background: linear-gradient(90deg, var(--teal), rgba(25,167,160,0)); }
    .panel .head {
        display: flex; align-items: center; gap: 9px;
        font-size: 0.68rem; font-weight: 700; letter-spacing: 0.1em;
        text-transform: uppercase; color: var(--ink-faint); margin-bottom: 3px;
    }
    .panel .head .led { width: 7px; height: 7px; border-radius: 50%; }
    .panel.c1 .head .led { background: var(--violet); box-shadow: 0 0 0 3px rgba(124,108,240,0.15); }
    .panel.c2 .head .led { background: var(--teal);   box-shadow: 0 0 0 3px rgba(25,167,160,0.15); }
    .panel .head-sub { font-size: 0.95rem; color: var(--ink); font-weight: 500; margin-bottom: 20px; }

    .row {
        display: flex; justify-content: space-between; align-items: center;
        padding: 13px 0; border-bottom: 1px solid var(--line-soft);
    }
    .row:last-of-type { border-bottom: none; }
    .row .k { font-size: 0.84rem; color: var(--ink-soft); }
    .row .v { font-size: 0.9rem; color: var(--ink); font-weight: 500; text-align: right; }

    /* ---- Colour-coded tags ---- */
    .tag {
        display: inline-block; padding: 4px 12px; border-radius: 8px;
        font-family: 'Geist Mono', monospace; font-size: 0.8rem; font-weight: 500;
        border: 1px solid transparent;
    }
    .t-violet { background: rgba(124,108,240,0.12); color: #5b4fd0; border-color: rgba(124,108,240,0.25); }
    .t-teal   { background: rgba(25,167,160,0.13);  color: #128079; border-color: rgba(25,167,160,0.26); }
    .t-amber  { background: rgba(224,150,47,0.14);  color: #b9750f; border-color: rgba(224,150,47,0.28); }
    .t-rose   { background: rgba(224,96,122,0.13);  color: #c33b5b; border-color: rgba(224,96,122,0.26); }
    .t-slate  { background: rgba(107,119,133,0.12); color: #525c68; border-color: rgba(107,119,133,0.25); }
    .t-muted  { background: transparent; color: var(--ink-faint); border: 1px dashed var(--line); }

    .chip {
        display: inline-block; margin: 0 5px 5px 0; padding: 4px 11px;
        border-radius: 8px; background: rgba(124,108,240,0.08);
        border: 1px solid rgba(124,108,240,0.2);
        font-family: 'Geist Mono', monospace; font-size: 0.8rem; color: #5b4fd0;
    }

    /* ---- Confidence meter ---- */
    .meter { display: inline-flex; align-items: center; gap: 10px; }
    .meter .track {
        width: 100px; height: 6px; border-radius: 999px;
        background: rgba(29,32,37,0.08); overflow: hidden;
    }
    .meter .fill {
        height: 100%; border-radius: 999px;
        background: linear-gradient(90deg, var(--violet), var(--teal));
    }
    .meter .pct { font-family: 'Geist Mono', monospace; font-size: 0.85rem; color: var(--ink); }

    /* ---- Summary ---- */
    .summary {
        margin-top: 18px; padding: 15px 17px; border-radius: 13px;
        background: linear-gradient(135deg, rgba(25,167,160,0.06), rgba(124,108,240,0.05));
        border: 1px solid var(--line-soft);
        font-size: 0.89rem; color: var(--ink-soft); line-height: 1.62;
    }

    /* ---- Sidebar ---- */
    [data-testid="stSidebar"] {
        background: rgba(255,255,255,0.42);
        backdrop-filter: blur(24px) saturate(150%);
        -webkit-backdrop-filter: blur(24px) saturate(150%);
        border-right: 1px solid var(--glass-edge);
    }
    .sb-title { font-size: 0.7rem; font-weight: 700; letter-spacing: 0.14em;
                text-transform: uppercase; color: var(--ink-faint); margin-bottom: 16px; }
    .stat {
        display: flex; align-items: center; gap: 10px;
        padding: 12px 14px; border-radius: 13px; margin-bottom: 9px;
        font-size: 0.84rem; color: var(--ink); font-weight: 450;
        background: rgba(255,255,255,0.5); border: 1px solid var(--glass-edge);
        box-shadow: 0 2px 8px rgba(40,40,80,0.04);
    }
    .dot { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
    .dot.on  { background: var(--teal);  box-shadow: 0 0 0 4px rgba(25,167,160,0.16); }
    .dot.off { background: var(--ink-faint); box-shadow: 0 0 0 4px rgba(138,144,154,0.12); }
    .sb-note { font-size: 0.81rem; color: var(--ink-faint); line-height: 1.7; }
    .sb-note a { color: var(--violet); text-decoration: none; font-weight: 500; }
    .sb-note a:hover { text-decoration: underline; }

    /* ---- Email preview ---- */
    .mail { padding: 19px 21px; margin-top: 2px; animation: rise 0.4s ease both; }
    .mail .subj { font-weight: 600; color: var(--ink); font-size: 0.95rem; margin-bottom: 11px;
                  display: flex; align-items: center; gap: 9px; }
    .mail .subj::before { content: ""; width: 4px; height: 16px; border-radius: 4px;
                          background: linear-gradient(180deg, var(--violet), var(--teal)); }
    .mail .body { color: var(--ink-soft); font-size: 0.88rem; white-space: pre-wrap; line-height: 1.62; }
    .mail .ctx  { margin-top: 13px; padding-top: 13px; border-top: 1px solid var(--line-soft);
                  color: var(--ink-faint); font-size: 0.81rem; }
    .mail .ctx b { font-weight: 600; color: var(--teal); }

    /* ---- Widgets ---- */
    .stButton button {
        border-radius: 12px; font-weight: 500; font-family: 'Geist', sans-serif;
        border: 1px solid var(--glass-edge); background: rgba(255,255,255,0.6);
        color: var(--ink); transition: all 0.18s ease;
    }
    .stButton button:hover {
        border-color: rgba(124,108,240,0.4); background: rgba(255,255,255,0.85);
        transform: translateY(-1px); box-shadow: 0 6px 16px rgba(124,108,240,0.14);
    }
    .stButton button[kind="primary"] {
        background: linear-gradient(110deg, var(--violet), var(--teal));
        color: #fff; border: none; font-weight: 600;
        box-shadow: 0 6px 18px rgba(124,108,240,0.3);
    }
    .stButton button[kind="primary"]:hover {
        transform: translateY(-1px); box-shadow: 0 10px 26px rgba(124,108,240,0.4);
    }
    .stButton button:disabled { opacity: 0.45; box-shadow: none; transform: none; }

    [data-testid="stSelectbox"] > div > div,
    .stTextInput input, .stTextArea textarea {
        border-radius: 12px !important; border-color: var(--glass-edge) !important;
        background: rgba(255,255,255,0.6) !important;
    }
    div[role="radiogroup"] { gap: 4px; }
    div[role="radiogroup"] label { font-size: 0.88rem; }

    .hint { font-size: 0.8rem; color: var(--ink-faint); margin-top: 8px; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Masthead
# ---------------------------------------------------------------------------
st.markdown(
    """
    <div class="mast">
        <div class="eyebrow"><span class="spark"></span>LangChain · Supply Chain Ops</div>
        <h1>Email Classification &amp;<br><span class="grad">Action Engine</span></h1>
        <p>Two composable chains classify an operational email, extract verified style references, and recommend the next action for the ops team.</p>
        <div class="flow">
            <span class="node lead">Email</span><span class="arr">→</span>
            <span class="node">Classify &amp; Extract</span><span class="arr">→</span>
            <span class="node">Recommend Action</span><span class="arr">→</span>
            <span class="node">Result</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Load sample emails
# ---------------------------------------------------------------------------
FIXTURES_PATH = ROOT / "fixtures" / "sample_emails.json"


@st.cache_data
def load_samples() -> list[dict]:
    with open(FIXTURES_PATH) as f:
        return json.load(f)["emails"]


samples = load_samples()
sample_labels = {e["id"]: e for e in samples}

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
api_key = os.getenv("GOOGLE_API_KEY", "")
imap_user = os.getenv("IMAP_USER", "")
imap_pw = os.getenv("IMAP_APP_PASSWORD", "")

with st.sidebar:
    st.markdown('<div class="sb-title">Connection</div>', unsafe_allow_html=True)

    gemini_dot = "on" if api_key else "off"
    gemini_txt = "Gemini API ready" if api_key else "Gemini API — key needed"
    st.markdown(
        f'<div class="stat"><span class="dot {gemini_dot}"></span>{gemini_txt}</div>',
        unsafe_allow_html=True,
    )

    gmail_dot = "on" if (imap_user and imap_pw) else "off"
    gmail_txt = f"Gmail · {imap_user}" if (imap_user and imap_pw) else "Gmail — not configured"
    st.markdown(
        f'<div class="stat"><span class="dot {gmail_dot}"></span>{gmail_txt}</div>',
        unsafe_allow_html=True,
    )

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown('<div class="sb-title">Setup</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="sb-note">'
        'Copy <code>.env.example</code> → <code>.env</code> and add your keys.<br><br>'
        'Gemini key — <a href="https://aistudio.google.com/app/apikey" target="_blank">AI Studio</a><br>'
        'Gmail — enable 2-Step Verification, then '
        '<a href="https://myaccount.google.com/apppasswords" target="_blank">create an App Password</a>.'
        '</div>',
        unsafe_allow_html=True,
    )

# ---------------------------------------------------------------------------
# Helpers — each category gets its own restrained colour
# ---------------------------------------------------------------------------
CAT_TAG = {
    "SAMPLING": "t-violet",
    "COSTING": "t-amber",
    "PURCHASE_ORDER": "t-teal",
    "GENERAL": "t-slate",
    "UNKNOWN": "t-rose",
}
PRI_TAG = {"HIGH": "t-rose", "MEDIUM": "t-amber", "LOW": "t-teal"}


def render_mail(subject: str, body: str, ctx: str = "", limit: int = 1200):
    body_show = body[:limit] + ("…" if len(body) > limit else "")
    ctx_html = f'<div class="ctx"><b>Thread context</b> &nbsp;{ctx}</div>' if ctx else ""
    st.markdown(
        f'<div class="glass mail">'
        f'<div class="subj">{subject or "—"}</div>'
        f'<div class="body">{body_show}</div>'
        f'{ctx_html}</div>',
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# 1 — Source
# ---------------------------------------------------------------------------
st.markdown('<div class="sec"><span class="badge">1</span>Source</div>', unsafe_allow_html=True)

input_mode = st.radio(
    "Input source",
    ["Sample email", "Type your own", "Fetch from Gmail"],
    horizontal=True,
    label_visibility="collapsed",
)

subject = body = thread_context = ""

if input_mode == "Sample email":
    chosen_id = st.selectbox(
        "Select sample",
        options=list(sample_labels.keys()),
        format_func=lambda k: sample_labels[k]["subject"][:74],
        label_visibility="collapsed",
    )
    chosen = sample_labels[chosen_id]
    subject, body, thread_context = chosen["subject"], chosen["body"], chosen["thread_context"]
    render_mail(subject, body, thread_context)

elif input_mode == "Type your own":
    subject = st.text_input("Subject", placeholder="e.g. Need mockup sample for RI15104")
    body = st.text_area("Body", height=150, placeholder="Email body…")
    thread_context = st.text_area("Thread context (optional)", height=80)

else:  # Fetch from Gmail
    c1, c2 = st.columns([3, 1])
    with c1:
        n_emails = st.slider("Recent emails", 1, 20, 5, label_visibility="collapsed")
    with c2:
        fetch_clicked = st.button(
            "Fetch", disabled=not (imap_user and imap_pw), use_container_width=True
        )

    if not (imap_user and imap_pw):
        st.markdown('<div class="hint">Add Gmail credentials to .env to enable fetch.</div>',
                    unsafe_allow_html=True)
    elif fetch_clicked:
        with st.spinner("Connecting to Gmail…"):
            try:
                from app.gmail_ingest import fetch_recent_emails

                st.session_state["fetched_emails"] = fetch_recent_emails(n_emails)
            except Exception as exc:
                st.error(f"Gmail fetch failed: {exc}")

    fetched_emails = st.session_state.get("fetched_emails", [])
    if fetched_emails:
        labels = [f"{i + 1}. {e.subject[:70]}" for i, e in enumerate(fetched_emails)]
        idx = st.selectbox("Select email", range(len(labels)), format_func=lambda i: labels[i])
        chosen_email = fetched_emails[idx]
        subject, body, thread_context = chosen_email.subject, chosen_email.body, chosen_email.thread_context
        render_mail(subject, body, thread_context, limit=800)

# ---------------------------------------------------------------------------
# 2 — Run
# ---------------------------------------------------------------------------
st.markdown('<div class="sec"><span class="badge">2</span>Run</div>', unsafe_allow_html=True)

run_clicked = st.button("Run pipeline", type="primary", disabled=not api_key, use_container_width=True)
if not api_key:
    st.markdown('<div class="hint">Set GOOGLE_API_KEY in .env to enable the pipeline.</div>',
                unsafe_allow_html=True)

if run_clicked and not subject:
    st.warning("Select or enter an email first.")

if run_clicked and subject:
    from app.chains import build_chain1, build_chain2
    from app.models import EmailInput

    email_input = EmailInput(subject=subject, body=body, thread_context=thread_context)

    st.markdown('<div class="sec"><span class="badge">3</span>Result</div>', unsafe_allow_html=True)
    col1, col2 = st.columns(2, gap="medium")

    # --- Chain 1 ---
    c1_result = None
    with col1:
        with st.spinner("Classifying…"):
            try:
                c1_result = build_chain1().invoke(email_input)
            except Exception as exc:
                st.error(f"Chain 1 error: {exc}")

        if c1_result:
            cat = c1_result.category.value
            cat_cls = CAT_TAG.get(cat, "t-slate")
            conf = c1_result.confidence
            ids_html = (
                "".join(f'<span class="chip">{i}</span>' for i in c1_result.extracted_ids)
                if c1_result.extracted_ids
                else '<span class="tag t-muted">none</span>'
            )
            st.markdown(
                f'''
                <div class="glass panel c1">
                    <div class="head"><span class="led"></span>Chain 1</div>
                    <div class="head-sub">Classify &amp; extract</div>
                    <div class="row"><span class="k">Category</span>
                        <span class="v"><span class="tag {cat_cls}">{cat}</span></span></div>
                    <div class="row"><span class="k">Confidence</span>
                        <span class="v"><span class="meter">
                            <span class="track"><span class="fill" style="width:{conf * 100:.0f}%"></span></span>
                            <span class="pct">{conf:.0%}</span></span></span></div>
                    <div class="row"><span class="k">Style IDs</span>
                        <span class="v">{ids_html}</span></div>
                </div>
                ''',
                unsafe_allow_html=True,
            )

    # --- Chain 2 ---
    with col2:
        if c1_result:
            with st.spinner("Recommending…"):
                try:
                    c2_result = build_chain2().invoke(c1_result)
                    pri = c2_result.priority.value
                    pri_cls = PRI_TAG.get(pri, "t-slate")
                    st.markdown(
                        f'''
                        <div class="glass panel c2">
                            <div class="head"><span class="led"></span>Chain 2</div>
                            <div class="head-sub">Recommend action</div>
                            <div class="row"><span class="k">Action</span>
                                <span class="v"><span class="tag t-teal">{c2_result.recommended_action}</span></span></div>
                            <div class="row"><span class="k">Priority</span>
                                <span class="v"><span class="tag {pri_cls}">{pri}</span></span></div>
                            <div class="summary">{c2_result.summary}</div>
                        </div>
                        ''',
                        unsafe_allow_html=True,
                    )
                except Exception as exc:
                    st.error(f"Chain 2 error: {exc}")
        else:
            st.info("Chain 1 must complete first.")
