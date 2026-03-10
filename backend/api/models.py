from __future__ import annotations
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum

class RuleSeverity(str, Enum):
    CRITICAL = "critical"
    HIGH     = "high"
    MEDIUM   = "medium"
    LOW      = "low"

class RuleCategory(str, Enum):
    DATE_VALIDATION     = "date_validation"
    DOCUMENT_COMPLIANCE = "document_compliance"
    DATA_MATCHING       = "data_matching"
    MISSING_DATA        = "missing_data"
    BOOKING_INTEGRITY   = "booking_integrity"

class Rule(BaseModel):
    id: str
    name: str
    description: str
    category: RuleCategory
    severity: RuleSeverity
    logic_description: str
    keywords: List[str]
    is_active: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class RuleCreate(BaseModel):
    name: str
    description: str
    category: RuleCategory
    severity: RuleSeverity
    logic_description: str
    keywords: List[str]

class RuleUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    category: Optional[RuleCategory] = None
    severity: Optional[RuleSeverity] = None
    logic_description: Optional[str] = None
    keywords: Optional[List[str]] = None
    is_active: Optional[bool] = None

class AnalyzeReportRequest(BaseModel):
    prompt: str
    report_id: Optional[str] = None
