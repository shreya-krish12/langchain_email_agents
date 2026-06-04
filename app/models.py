from enum import Enum
from pydantic import BaseModel, Field


class EmailInput(BaseModel):
    subject: str
    body: str
    thread_context: str = ""


class EmailCategory(str, Enum):
    SAMPLING = "SAMPLING"
    COSTING = "COSTING"
    PURCHASE_ORDER = "PURCHASE_ORDER"
    GENERAL = "GENERAL"
    UNKNOWN = "UNKNOWN"
    SECURITY="SECURITY"


class ClassificationResult(BaseModel):
    category: EmailCategory
    extracted_ids: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)


class Priority(str, Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class ActionResult(BaseModel):
    recommended_action: str
    priority: Priority
    summary: str
