import re

from app.models import EmailInput

# Matches RI followed by one-or-more digits, or ST- followed by one-or-more digits.
# Word boundaries prevent partial matches (e.g. "RI" inside another token).
_STYLE_ID_PATTERN = re.compile(r"\b(RI\d+|ST-\d+)\b")


def extract_ids(text: str) -> list[str]:
    """Return deduplicated, uppercase style IDs found in text."""
    seen: set[str] = set()
    result: list[str] = []
    for match in _STYLE_ID_PATTERN.finditer(text.upper()):
        value = match.group()
        if value not in seen:
            seen.add(value)
            result.append(value)
    return result


def validate_ids(candidate_ids: list[str], email: EmailInput) -> list[str]:
    """Keep only IDs that match the style-ID pattern AND appear in the email text.

    This is the anti-hallucination gate: an LLM-supplied ID is discarded if it
    either doesn't conform to the regex or isn't literally present in the source.
    """
    full_text = (email.subject + " " + email.body + " " + email.thread_context).upper()
    return [
        cid for cid in candidate_ids
        if _STYLE_ID_PATTERN.fullmatch(cid.upper()) and cid.upper() in full_text
    ]
