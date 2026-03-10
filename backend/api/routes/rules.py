"""Rules CRUD Routes."""

from __future__ import annotations
import uuid
from datetime import datetime
from typing import List

from fastapi import APIRouter, HTTPException
from loguru import logger

from core.models import Rule, RuleCreate, RuleUpdate
from vector_db.chroma_client import ChromaClient

router = APIRouter()


def _db() -> ChromaClient:
    return ChromaClient()


def _normalize(raw: dict) -> dict:
    """
    Coerce any stale enum repr strings stored in ChromaDB back to plain values.
    e.g. 'RuleCategory.DATA_MATCHING' -> 'data_matching'
    """
    for field in ("category", "severity"):
        val = raw.get(field)
        if isinstance(val, str) and "." in val:
            raw[field] = val.split(".")[-1].lower()
    return raw


@router.get("/", response_model=List[Rule])
async def list_rules(active_only: bool = False):
    rules = await _db().list_rules()
    if active_only:
        rules = [r for r in rules if r.get("is_active", True)]
    return [Rule(**_normalize(r)) for r in rules]


@router.post("/", response_model=Rule)
async def create_rule(body: RuleCreate):
    now = datetime.utcnow().isoformat()
    rule = Rule(id=str(uuid.uuid4()), **body.model_dump(), created_at=now, updated_at=now)
    # model_dump with mode="json" guarantees enum values are plain strings
    await _db().upsert_rule(rule.model_dump(mode="json"))
    logger.info(f"Rule created: {rule.id} — {rule.name}")
    return rule


@router.get("/{rule_id}", response_model=Rule)
async def get_rule(rule_id: str):
    r = await _db().get_rule(rule_id)
    if not r:
        raise HTTPException(404, f"Rule {rule_id} not found")
    return Rule(**_normalize(r))


@router.put("/{rule_id}", response_model=Rule)
async def update_rule(rule_id: str, body: RuleUpdate):
    db = _db()
    existing = await db.get_rule(rule_id)
    if not existing:
        raise HTTPException(404, f"Rule {rule_id} not found")
    updates = {k: v for k, v in body.model_dump(mode="json").items() if v is not None}
    existing.update(updates)
    existing["updated_at"] = datetime.utcnow().isoformat()
    await db.upsert_rule(_normalize(existing))
    return Rule(**_normalize(existing))


@router.delete("/{rule_id}")
async def delete_rule(rule_id: str):
    db = _db()
    if not await db.get_rule(rule_id):
        raise HTTPException(404, f"Rule {rule_id} not found")
    await db.delete_rule(rule_id)
    return {"message": f"Rule {rule_id} deleted"}


@router.patch("/{rule_id}/toggle")
async def toggle_rule(rule_id: str):
    db = _db()
    existing = await db.get_rule(rule_id)
    if not existing:
        raise HTTPException(404, f"Rule {rule_id} not found")
    existing["is_active"] = not existing.get("is_active", True)
    existing["updated_at"] = datetime.utcnow().isoformat()
    await db.upsert_rule(existing)
    state = "enabled" if existing["is_active"] else "disabled"
    return {"message": f"Rule {state}", "is_active": existing["is_active"]}