import pytest
from langchain_core.runnables import RunnableLambda

from app.chains import build_chain1, build_chain2, build_pipeline
from app.extractors import extract_ids, validate_ids
from app.models import (
    ActionResult,
    ClassificationResult,
    EmailCategory,
    EmailInput,
    Priority,
)



# ---------------------------------------------------------------------------
# Fake classifiers / summarizers for offline testing
# ---------------------------------------------------------------------------

def _make_classifier(category: EmailCategory, ids: list[str], confidence: float = 0.95):
    """Return a RunnableLambda that ignores its input and emits a canned ClassificationResult."""
    def _fn(_):
        return ClassificationResult(category=category, extracted_ids=ids, confidence=confidence)
    return RunnableLambda(_fn)


def _make_summarizer(text: str):
    """Return a RunnableLambda that always returns the same summary string."""
    return RunnableLambda(lambda _: text)


# ---------------------------------------------------------------------------
# Chain 1 tests
# ---------------------------------------------------------------------------

def test_chain1_sampling_extracts_id():
    """README example 1: SAMPLING email with RI15104 present in the text."""
    email = EmailInput(
        subject="Need mockup sample for RI15104",
        body="Hi, please arrange mockup sample for RI15104 with trims. Thanks.",
        thread_context="First order from this buyer.",
    )
    # Classifier claims RI15104 — it's in the text, so validate_ids keeps it.
    chain1 = build_chain1(classifier=_make_classifier(EmailCategory.SAMPLING, ["RI15104"]))
    result = chain1.invoke(email)

    assert result.category == EmailCategory.SAMPLING
    assert result.extracted_ids == ["RI15104"]
    assert result.confidence == pytest.approx(0.95)


def test_chain1_hallucinated_id_is_stripped():
    """Fake LLM returns RI99999 which is NOT in the email — validate_ids must drop it."""
    email = EmailInput(
        subject="Need mockup sample for RI15104",
        body="Hi, please arrange mockup sample for RI15104 with trims.",
        thread_context="",
    )
    chain1 = build_chain1(
        classifier=_make_classifier(EmailCategory.SAMPLING, ["RI15104", "RI99999"])
    )
    result = chain1.invoke(email)

    assert "RI15104" in result.extracted_ids
    assert "RI99999" not in result.extracted_ids


def test_chain1_general_no_ids():
    """README example 2: GENERAL email has no style IDs."""
    email = EmailInput(
        subject="Following up",
        body="Any update on the previous discussion?",
        thread_context="Previous context about a costing discussion.",
    )
    chain1 = build_chain1(classifier=_make_classifier(EmailCategory.GENERAL, [], 0.88))
    result = chain1.invoke(email)

    assert result.category == EmailCategory.GENERAL
    assert result.extracted_ids == []


# ---------------------------------------------------------------------------
# Chain 2 tests
# ---------------------------------------------------------------------------

def test_chain2_sampling_maps_to_correct_action():
    """SAMPLING -> CREATE_SAMPLE_TASK / HIGH."""
    clf = ClassificationResult(
        category=EmailCategory.SAMPLING,
        extracted_ids=["RI15104"],
        confidence=0.95,
    )
    chain2 = build_chain2(summarizer=_make_summarizer("Buyer requested mockup sample for style RI15104."))
    result = chain2.invoke(clf)

    assert result.recommended_action == "CREATE_SAMPLE_TASK"
    assert result.priority == Priority.HIGH
    assert "RI15104" in result.summary


def test_chain2_general_maps_to_no_action():
    """GENERAL -> NO_ACTION / LOW."""
    clf = ClassificationResult(
        category=EmailCategory.GENERAL,
        extracted_ids=[],
        confidence=0.88,
    )
    chain2 = build_chain2(summarizer=_make_summarizer("General follow-up, no immediate action needed."))
    result = chain2.invoke(clf)

    assert result.recommended_action == "NO_ACTION"
    assert result.priority == Priority.LOW


def test_chain2_purchase_order_maps_correctly():
    clf = ClassificationResult(
        category=EmailCategory.PURCHASE_ORDER,
        extracted_ids=[],
        confidence=0.9,
    )
    chain2 = build_chain2(summarizer=_make_summarizer("PO received, processing shipment booking."))
    result = chain2.invoke(clf)

    assert result.recommended_action == "PROCESS_PO"
    assert result.priority == Priority.HIGH


def test_chain2_unknown_routes_to_human():
    clf = ClassificationResult(
        category=EmailCategory.UNKNOWN,
        extracted_ids=[],
        confidence=0.3,
    )
    chain2 = build_chain2(summarizer=_make_summarizer("Undelivered mail bounce — route to human."))
    result = chain2.invoke(clf)

    assert result.recommended_action == "ROUTE_TO_HUMAN"
    assert result.priority == Priority.LOW


# ---------------------------------------------------------------------------
# Full pipeline tests (end-to-end, offline)
# ---------------------------------------------------------------------------

def test_pipeline_sampling_end_to_end():
    """README example 1 through the full pipeline: EmailInput -> ActionResult."""
    email = EmailInput(
        subject="Need mockup sample for RI15104",
        body="Hi, please arrange mockup sample for RI15104 with trims. Thanks.",
        thread_context="First order from this buyer.",
    )
    pipeline = build_pipeline(
        classifier=_make_classifier(EmailCategory.SAMPLING, ["RI15104"]),
        summarizer=_make_summarizer("Buyer requested mockup sample for style RI15104."),
    )
    result = pipeline.invoke(email)

    assert isinstance(result, ActionResult)
    assert result.recommended_action == "CREATE_SAMPLE_TASK"
    assert result.priority == Priority.HIGH


def test_pipeline_general_end_to_end():
    """README example 2 through the full pipeline: EmailInput -> ActionResult."""
    email = EmailInput(
        subject="Following up",
        body="Any update on the previous discussion?",
        thread_context="Previous context about a costing discussion.",
    )
    pipeline = build_pipeline(
        classifier=_make_classifier(EmailCategory.GENERAL, [], 0.88),
        summarizer=_make_summarizer("General follow-up, no immediate action needed."),
    )
    result = pipeline.invoke(email)

    assert isinstance(result, ActionResult)
    assert result.recommended_action == "NO_ACTION"
    assert result.priority == Priority.LOW


# --- extract_ids ---

def test_extract_ri_style_id():
    assert "RI15104" in extract_ids("Need mockup sample for RI15104 with trims.")


def test_extract_st_style_id():
    assert "ST-2045" in extract_ids("RE: S27 FM Sample Yardage Request - ST-2045")


def test_po_number_not_extracted():
    text = "RE: PO# 234917(3033031) - Not Reflected into GTN Portal"
    assert extract_ids(text) == []


def test_awb_number_not_extracted():
    text = "yardage sent via DHL AWB 9619285281 for Spring 27 fabric development"
    assert extract_ids(text) == []


def test_multiple_ids_deduplicated():
    text = "RI15104 and ST-2045 and RI15104 again"
    ids = extract_ids(text)
    assert ids.count("RI15104") == 1
    assert "ST-2045" in ids


def test_extract_ids_case_insensitive():
    # The regex normalises to uppercase; lowercase input should still match.
    ids = extract_ids("please check ri15104 and st-2045")
    assert "RI15104" in ids
    assert "ST-2045" in ids


# --- validate_ids ---

def test_validate_keeps_present_id():
    email = EmailInput(
        subject="Need mockup sample for RI15104",
        body="Please arrange mockup sample for RI15104 with trims.",
        thread_context="",
    )
    assert validate_ids(["RI15104"], email) == ["RI15104"]


def test_validate_drops_absent_id():
    """RI99999 is a valid pattern but does not appear in the email — must be dropped."""
    email = EmailInput(
        subject="Need mockup sample for RI15104",
        body="Please arrange mockup sample for RI15104 with trims.",
        thread_context="",
    )
    assert validate_ids(["RI99999"], email) == []


def test_validate_drops_invalid_pattern():
    """A bare number is not a style ID regardless of whether it appears in the text."""
    email = EmailInput(
        subject="PO 234917 update",
        body="Please confirm PO 234917.",
        thread_context="",
    )
    assert validate_ids(["234917"], email) == []


def test_validate_id_present_only_in_thread_context():
    """IDs found only in thread_context should also pass validation."""
    email = EmailInput(
        subject="Revised costing submission",
        body="Any update on the revised costing we discussed?",
        thread_context="Thread about ST-2045 and RI15201 costing for Fall 26 program.",
    )
    result = validate_ids(["ST-2045", "RI15201"], email)
    assert "ST-2045" in result
    assert "RI15201" in result


def test_validate_mixed_valid_and_hallucinated():
    email = EmailInput(
        subject="GARAN OLX FIT Sample Request - RI14822",
        body="Kindly initiate proto sample for style RI14822.",
        thread_context="",
    )
    result = validate_ids(["RI14822", "RI00001"], email)
    assert result == ["RI14822"]

