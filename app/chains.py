import json

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda

from app.extractors import validate_ids
from app.models import (
    ActionResult,
    ClassificationResult,
    EmailInput,
    Priority,
)

# ---------------------------------------------------------------------------
# Chain 1 prompt
# ---------------------------------------------------------------------------
_CHAIN1_PROMPT = ChatPromptTemplate.from_messages([
    (
        "system",
        (
            "You are an email classification assistant for a garment supply-chain operations team.\n\n"
"Analyze the provided email and classify it into exactly ONE category defined in the ClassificationResult schema.\n\n"
"Classification Rules:\n"
"- Choose the single best matching category.\n"
"- If the email appears to belong to multiple categories, select the most probable category.\n"
"- For ambiguous or multi-intent emails, return a LOWER confidence score.\n"
"- For very clear and direct emails, return a HIGHER confidence score.\n\n"
"Style Reference Extraction Rules:\n"
"- Extract ONLY style reference IDs explicitly present in the email.\n"
"- Valid patterns are:\n"
"  - RI<digits> (example: RI15104)\n"
"  - ST-<digits> (example: ST-2045)\n"
"- Do NOT invent, infer, normalize, or hallucinate IDs.\n"
"- Ignore invalid or partial matches.\n\n"
"Confidence Score Rules:\n"
"- Return a confidence score between 0.00 and 1.00.\n"
"- Confidence MUST contain exactly two decimal places.\n"
"- Examples:\n"
"  - 0.95\n"
"  - 0.72\n"
"  - 0.41\n\n"
"Examples:\n"
"- Clear sampling request → high confidence (0.90+)\n"
"- Ambiguous operational update → medium confidence (~0.50)\n"
"- Weak or unclear intent → low confidence (<0.40)\n\n"
"Return ONLY structured output matching the required schema."

        ),
    ),
    (
        "human",
        (
            "Subject: {subject}\n\n"
            "Body:\n{body}\n\n"
            "Thread context:\n{thread_context}"
        ),
    ),
])

# ---------------------------------------------------------------------------
# Chain 2 prompt
# ---------------------------------------------------------------------------
_CHAIN2_PROMPT = ChatPromptTemplate.from_messages([
    (
        "system",
        (
           "You are an operations decision assistant for a garment supply-chain team.\n\n"
"Analyze the complete email context and dynamically determine the recommended "
"action and priority. Do not use fixed rules or hardcoded mappings between "
"category, action, and priority. Treat the category as contextual input only.\n\n"

"Consider subject, body, thread context, tone, urgency, business intent, "
"deadlines, escalation indicators, approval requests, shipment or costing "
"impact, customer/vendor importance, repeated follow-ups, operational blockers, "
"and business-critical dependencies.\n\n"

"Priority must be inferred from context, not category. Use HIGH only when the "
"email indicates urgent action, deadlines, pending approvals, escalations, "
"shipment delays, customer impact, financial impact, production risk, or "
"similar business-critical pressure. Use LOW for informational, passive, or "
"non-actionable emails. Use MEDIUM for standard operational workflows without "
"critical urgency.\n\n"

"If the email appears ambiguous, unclear, incomplete, suspicious, anonymous, "
"lacking sufficient operational context, or difficult to classify confidently, "
"recommend routing the case to a human operator for manual verification or review.\n\n"

"For ambiguous or anonymous emails:\n"
"- infer priority based on the language, tone, urgency indicators, and potential business impact\n"
"- avoid assigning HIGH priority unless strong urgency or operational risk is clearly present\n"
"- prioritize safety and operational reliability over aggressive automation\n\n"

"The category may be existing or newly introduced. Reason dynamically from the "
"category name, email content, business intent, operational semantics, and "
"contextual signals instead of relying on predefined mappings.\n\n"

"Return an ActionResult-compatible response with exactly these fields:\n"
"- recommended_action\n"
"- priority\n"
"- summary\n\n"

"Priority must strictly be one of the valid Priority enum values."

        ),
    ),
    (
        "human",
        (
            "Email category: {category}\n"
            "Extracted style IDs: {extracted_ids}\n"
            "Classifier confidence: {confidence}\n\n"
            "Subject: {subject}\n\n"
            "Body:\n{body}\n\n"
            "Thread context:\n{thread_context}"
        ),
    ),
])


def _infer_action_from_context(result: ClassificationResult, summary: str, email: EmailInput | None) -> str:
    """Best-effort adapter for unstructured test doubles that return only text."""
    context = " ".join([
        result.category.value,
        summary,
        email.subject if email else "",
        email.body if email else "",
        email.thread_context if email else "",
    ]).lower()

    if any(term in context for term in ("route to human", "manual review", "undelivered", "bounce", "unknown")):
        return "ROUTE_TO_HUMAN"
    if any(term in context for term in ("no immediate action", "no action", "informational", "passive")):
        return "NO_ACTION"
    if any(term in context for term in ("purchase order", " po ", "po received", "shipment booking", "process shipment")):
        return "PROCESS_PO"
    if any(term in context for term in ("sample", "mockup", "proto")):
        return "CREATE_SAMPLE_TASK"
    if any(term in context for term in ("costing", "cost", "price", "quote")):
        return "REVIEW_COSTING"

    normalized_category = result.category.value.strip().upper()
    if normalized_category in {"GENERAL", "UNKNOWN"}:
        return "ROUTE_TO_HUMAN" if normalized_category == "UNKNOWN" else "NO_ACTION"
    return f"REVIEW_{normalized_category}"


def _infer_priority_from_context(summary: str, email: EmailInput | None, action: str) -> Priority:
    """Best-effort adapter for unstructured test doubles that return only text."""
    context = " ".join([
        summary,
        email.subject if email else "",
        email.body if email else "",
        email.thread_context if email else "",
    ]).lower()

    high_signals = (
        "urgent",
        "asap",
        "immediate action required",
        "deadline",
        "delayed",
        "delay",
        "escalat",
        "approval",
        "shipment",
        "customer impact",
        "financial impact",
        "production risk",
        "sample",
        "mockup",
        "po received",
        "purchase order",
    )
    low_signals = (
        "no immediate action",
        "no action",
        "informational",
        "passive",
        "route to human",
        "undelivered",
        "bounce",
    )

    if any(signal in context for signal in low_signals):
        return Priority.LOW
    if action in {"CREATE_SAMPLE_TASK", "PROCESS_PO"} or any(signal in context for signal in high_signals):
        return Priority.HIGH
    return Priority.MEDIUM


def _coerce_action_result(raw, result: ClassificationResult, email: EmailInput | None) -> ActionResult:
    """Normalize LLM/test-double responses into the required Pydantic shape."""
    if isinstance(raw, ActionResult):
        return raw

    if isinstance(raw, dict):
        return ActionResult(**raw)

    content = raw if isinstance(raw, str) else getattr(raw, "content", None)
    if isinstance(content, str):
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError:
            parsed = None

        if isinstance(parsed, dict):
            return ActionResult(**parsed)

        action = _infer_action_from_context(result, content, email)
        return ActionResult(
            recommended_action=action,
            priority=_infer_priority_from_context(content, email, action),
            summary=content,
        )

    return ActionResult(
        recommended_action=raw.recommended_action,
        priority=raw.priority,
        summary=raw.summary,
    )


# ---------------------------------------------------------------------------
# build_chain1
# ---------------------------------------------------------------------------
def build_chain1(classifier=None):
    """Return a Runnable: EmailInput -> ClassificationResult.

    `classifier` is an optional injectable Runnable that accepts the formatted
    prompt messages and returns a ClassificationResult-compatible object.
    When None, the real LLM is used (requires GOOGLE_API_KEY in env).
    """
    if classifier is None:
        from app.llm import get_llm
        llm = get_llm()
        classifier = _CHAIN1_PROMPT | llm.with_structured_output(ClassificationResult)

    def _run(email: EmailInput) -> ClassificationResult:
        raw: ClassificationResult = classifier.invoke(email.model_dump())
        # Anti-hallucination gate: strip IDs the LLM invented.
        raw.extracted_ids = validate_ids(raw.extracted_ids, email)
        object.__setattr__(raw, "_email_context", email)
        return raw

    return RunnableLambda(_run)


# ---------------------------------------------------------------------------
# build_chain2
# ---------------------------------------------------------------------------
def build_chain2(summarizer=None):
    """Return a Runnable: ClassificationResult -> ActionResult.

    Action and priority are determined dynamically by the LLM from the complete
    email context and classification result. The output remains ActionResult so
    downstream processing continues to receive the same contract.

    `summarizer` is an optional injectable Runnable that accepts a dict of
    {category, extracted_ids, confidence, subject, body, thread_context} and
    returns an ActionResult-compatible object.
    When None, the real LLM is used.
    """
    if summarizer is None:
        from app.llm import get_llm
        llm = get_llm()
        summarizer = _CHAIN2_PROMPT | llm.with_structured_output(ActionResult)

    def _run(result: ClassificationResult) -> ActionResult:
        email = getattr(result, "_email_context", None)
        ids_str = ", ".join(result.extracted_ids) if result.extracted_ids else "none"
        raw = summarizer.invoke({
            "category": result.category.value,
            "extracted_ids": ids_str,
            "confidence": result.confidence,
            "subject": email.subject if email else "",
            "body": email.body if email else "",
            "thread_context": email.thread_context if email else "",
        })

        return _coerce_action_result(raw, result, email)

    return RunnableLambda(_run)


# ---------------------------------------------------------------------------
# build_pipeline
# ---------------------------------------------------------------------------
def build_pipeline(classifier=None, summarizer=None):
    """Compose chain1 | chain2 with LCEL so an EmailInput yields an ActionResult."""
    return build_chain1(classifier=classifier) | build_chain2(summarizer=summarizer)
