"""Shared Pydantic models for the entire platform."""

from __future__ import annotations
from pydantic import BaseModel, Field, field_validator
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


def _coerce_enum(enum_cls, v):
    """
    Handles stale ChromaDB values like 'RuleCategory.DATA_MATCHING'
    and normalises them to 'data_matching'.
    """
    if isinstance(v, str) and "." in v:
        return enum_cls(v.split(".")[-1].lower())
    return v


class Rule(BaseModel):
    id:                str
    name:              str
    description:       str
    category:          RuleCategory
    severity:          RuleSeverity
    logic_description: str
    keywords:          List[str]
    is_active:         bool = True
    created_at:        str  = Field(default_factory=lambda: datetime.utcnow().isoformat())
    updated_at:        str  = Field(default_factory=lambda: datetime.utcnow().isoformat())

    model_config = {"use_enum_values": True}

    @field_validator("category", mode="before")
    @classmethod
    def coerce_category(cls, v):
        return _coerce_enum(RuleCategory, v)

    @field_validator("severity", mode="before")
    @classmethod
    def coerce_severity(cls, v):
        return _coerce_enum(RuleSeverity, v)


class RuleCreate(BaseModel):
    name:              str
    description:       str
    category:          RuleCategory
    severity:          RuleSeverity
    logic_description: str
    keywords:          List[str]

    model_config = {"use_enum_values": True}

    @field_validator("category", mode="before")
    @classmethod
    def coerce_category(cls, v):
        return _coerce_enum(RuleCategory, v)

    @field_validator("severity", mode="before")
    @classmethod
    def coerce_severity(cls, v):
        return _coerce_enum(RuleSeverity, v)


class RuleUpdate(BaseModel):
    name:              Optional[str]          = None
    description:       Optional[str]          = None
    category:          Optional[RuleCategory] = None
    severity:          Optional[RuleSeverity] = None
    logic_description: Optional[str]          = None
    keywords:          Optional[List[str]]    = None
    is_active:         Optional[bool]         = None

    model_config = {"use_enum_values": True}

    @field_validator("category", mode="before")
    @classmethod
    def coerce_category(cls, v):
        return _coerce_enum(RuleCategory, v) if v is not None else v

    @field_validator("severity", mode="before")
    @classmethod
    def coerce_severity(cls, v):
        return _coerce_enum(RuleSeverity, v) if v is not None else v


class Violation(BaseModel):
    row_index:        int
    rule_id:          str
    rule_name:        str
    severity:         str
    message:          str
    affected_columns: List[str]
    actual_values:    Dict[str, Any]


class AnalyzeReportRequest(BaseModel):
    prompt:    str
    report_id: Optional[str] = None