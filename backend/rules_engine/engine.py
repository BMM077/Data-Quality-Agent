"""
Rule Engine — Hybrid deterministic + AI-assisted validation.
"""

from __future__ import annotations

import asyncio
import json
import re
from typing import Any, Dict, List, Tuple

import pandas as pd
from loguru import logger

from core.openrouter import chat
from rules_engine.validators import VALIDATOR_MAP, _empty, _find_col, _to_date, _viol
from vector_db.chroma_client import ChromaClient

# ── Constants ─────────────────────────────────────────────────────────────────

# Single AI call row cap. Rows beyond this are sampled, not batched.
# One call per rule, always. No loops.
_AI_MAX_ROWS  = 30
_AI_TIMEOUT   = 60.0

_SEV_RANK = {"critical": 0, "high": 1, "medium": 2, "low": 3}


# ── Main engine ───────────────────────────────────────────────────────────────

class RuleEngine:
    def __init__(self):
        self._chroma = ChromaClient()

    async def initialize(self):
        await self._chroma.initialize()

    async def run(self, df: pd.DataFrame, column_context: str = "") -> Dict[str, Any]:
        if not column_context:
            column_context = _build_context(df)

        logger.info(f"Rule engine: {len(df)} rows | context: {column_context[:120]}...")

        semantic_rules = await self._chroma.semantic_search(column_context, n=50)
        all_rules = await self._chroma.list_rules()

        # De-duplicate semantic hits by id while preserving best-ranked hit first.
        deduped_semantic_rules: List[Dict[str, Any]] = []
        seen_ids = set()
        for rule in semantic_rules:
            rid = str(rule.get("id", "")).strip()
            if not rid or rid in seen_ids:
                continue
            seen_ids.add(rid)
            # Normalize keywords shape early for both deterministic and AI paths.
            rule["keywords"] = _normalize_keywords(rule.get("keywords", []))
            deduped_semantic_rules.append(rule)

        # Normalize all rules too so deterministic fallback can run reliably.
        for rule in all_rules:
            rule["keywords"] = _normalize_keywords(rule.get("keywords", []))

        logger.info(f"Rules retrieved (deduped): {len(deduped_semantic_rules)}")

        deterministic_rules = []
        dynamic_rules = []

        # Collect deterministic validators from all active rules,
        # and AI-assisted rules from semantic hits + active rules without validators.
        det_by_key: Dict[str, Tuple[Dict[str, Any], Any]] = {}
        dynamic_ids: set = set()

        # Pass 1: semantic hits (already filtered to active by semantic_search).
        for rule in deduped_semantic_rules:
            fn_key = _resolve_fn_key(rule.get("id", ""), rule.get("name", ""))
            fn = VALIDATOR_MAP.get(fn_key)
            if fn and fn_key not in det_by_key:
                det_by_key[fn_key] = (rule, fn)
            elif not fn:
                rid = rule.get("id", "")
                if rid not in dynamic_ids:
                    dynamic_rules.append(rule)
                    dynamic_ids.add(rid)

        # Pass 2: backfill from all active rules.
        for rule in all_rules:
            if not _is_rule_active(rule.get("is_active", True)):
                continue
            rid = rule.get("id", "")
            fn_key = _resolve_fn_key(rid, rule.get("name", ""))
            fn = VALIDATOR_MAP.get(fn_key)
            if fn and fn_key not in det_by_key:
                det_by_key[fn_key] = (rule, fn)
            elif not fn and rid not in dynamic_ids:
                dynamic_rules.append(rule)
                dynamic_ids.add(rid)

        deterministic_rules = list(det_by_key.values())

        logger.info(
            f"Deterministic: {len(deterministic_rules)} rules | "
            f"AI-assisted: {len(dynamic_rules)} rules"
        )

        rules_applied = len(deterministic_rules) + len(dynamic_rules)

        all_violations: List[Dict] = []
        rules_triggered: List[str] = []

        # ── Phase 1: deterministic ────────────────────────────────────────────
        for rule, fn in deterministic_rules:
            try:
                viols = fn(df, rule)
                if viols:
                    all_violations.extend(viols)
                    rules_triggered.append(rule.get("name", ""))
                    logger.info(f"  [DET] {rule['name']}: {len(viols)} violation(s)")
                else:
                    logger.debug(f"  [DET] {rule['name']}: clean")
            except Exception as exc:
                logger.error(f"  [DET] {rule['name']} error: {exc}")
                # Attempt timezone-safe retry for datetime comparison errors
                if "tz-naive" in str(exc) or "tz-aware" in str(exc):
                    try:
                        df_fixed = _strip_timezones(df)
                        viols    = fn(df_fixed, rule)
                        if viols:
                            all_violations.extend(viols)
                            rules_triggered.append(rule.get("name", ""))
                            logger.info(f"  [DET] {rule['name']} (tz-fixed): {len(viols)} violation(s)")
                    except Exception as exc2:
                        logger.error(f"  [DET] {rule['name']} tz-retry failed: {exc2}")

        # ── Phase 2: AI — one call per rule, fired concurrently ───────────────
        if dynamic_rules:
            logger.info(f"Starting AI validation for {len(dynamic_rules)} dynamic rule(s)...")
            tasks   = [_validate_one_rule_ai(df, rule) for rule in dynamic_rules]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            for rule, result in zip(dynamic_rules, results):
                if isinstance(result, Exception):
                    logger.error(f"  [AI] {rule.get('name')}: {result}")
                    continue
                viols, triggered = result
                if viols:
                    all_violations.extend(viols)
                if triggered:
                    rules_triggered.append(rule.get("name", ""))

            logger.info("AI validation complete.")

        return {
            "violations":      all_violations,
            "rules_applied":   rules_applied,
            "rules_triggered": list(set(rules_triggered)),
            "total_rows":      len(df),
        }


# ── AI: one call per rule, no internal loops ──────────────────────────────────

async def _validate_one_rule_ai(
    df: pd.DataFrame,
    rule: Dict,
) -> Tuple[List[Dict], bool]:
    """
    Validate one dynamic rule against the dataframe.
    Makes exactly ONE AI call — no retries, no batching loops.
    Returns (violations, was_triggered).
    """
    keywords = _normalize_keywords(rule.get("keywords") or [])
    matched_cols = _resolve_columns(df, keywords)

    if not matched_cols:
        logger.debug(f"  [AI] {rule['name']}: no matching columns for {keywords[:4]} — skip")
        return [], False

    # Only rows where at least one relevant column is populated by business-empty logic.
    candidate_mask = df[matched_cols].apply(lambda row: any(not _empty(v) for v in row), axis=1)
    candidate_df = df[candidate_mask][matched_cols].copy()

    if candidate_df.empty:
        logger.debug(f"  [AI] {rule['name']}: all candidate rows empty — skip")
        return [], False

    total_candidates = len(candidate_df)

    # Sample down to _AI_MAX_ROWS if needed — stratified, not just head()
    if total_candidates > _AI_MAX_ROWS:
        candidate_df = _stratified_sample(candidate_df, _AI_MAX_ROWS)
        logger.info(
            f"  [AI] {rule['name']}: {total_candidates} candidates "
            f"— sampled {_AI_MAX_ROWS} for single AI call"
        )

    # Serialise rows for the prompt
    rows_payload = _serialise_rows(candidate_df, matched_cols)

    logger.info(f"  [AI] {rule['name']}: sending {len(rows_payload)} rows in one call")

    try:
        raw = await asyncio.wait_for(
            chat(
                system=_SYSTEM_PROMPT,
                user=_build_user_prompt(rule, rows_payload),
                temperature=0.0,
                max_tokens=2000,
            ),
            timeout=_AI_TIMEOUT,
        )
    except asyncio.TimeoutError:
        logger.error(f"  [AI] {rule['name']}: timed out after {_AI_TIMEOUT}s")
        return [], False
    except Exception as exc:
        logger.error(f"  [AI] {rule['name']}: API error — {exc}")
        return [], False

    violations = _parse_ai_response(raw, rule)
    return violations, len(violations) > 0


# ── Prompt construction ───────────────────────────────────────────────────────

_SYSTEM_PROMPT = """You are a data quality validation engine for a logistics freight-forwarding platform.

Your job: evaluate whether each data row violates a specific business rule.

RULES YOU MUST FOLLOW:
1. Respond ONLY with a valid JSON array. No prose, no markdown fences, no explanation.
2. Return exactly one verdict object per input row.
3. Only verdict "fail" if you are CERTAIN the row violates the rule based on actual values.
4. If a field is null/missing and the rule does not explicitly require it, return "pass".
5. When uncertain, return "pass". False negatives are acceptable. False positives are not.
6. Base verdicts only on the rule's logic_description and the actual field values shown.
7. The "reason" field must quote specific field values that caused the failure.

OUTPUT SCHEMA — exactly this, nothing else:
[
  {
    "row_index": <integer>,
    "verdict": "pass" | "fail",
    "reason": "<specific reason quoting actual values, or empty string if pass>",
    "affected_columns": ["col1", "col2"]
  }
]"""


def _build_user_prompt(rule: Dict, rows: List[Dict]) -> str:
    rule_block = json.dumps({
        "name":              rule.get("name", ""),
        "description":       rule.get("description", ""),
        "logic_description": rule.get("logic_description", ""),
        "category":          rule.get("category", ""),
        "severity":          rule.get("severity", "medium"),
        "keywords":          rule.get("keywords", []),
    }, indent=2)

    return (
        f"RULE:\n{rule_block}\n\n"
        f"ROWS TO EVALUATE ({len(rows)} rows):\n"
        f"{json.dumps(rows, indent=2, default=str)}\n\n"
        f"Return the JSON array of verdicts only."
    )


# ── Response parser ───────────────────────────────────────────────────────────

def _parse_ai_response(raw: str, rule: Dict) -> List[Dict]:
    if not raw or not raw.strip():
        logger.warning(f"  [AI] {rule['name']}: empty response")
        return []

    cleaned = re.sub(r"```(?:json)?", "", raw).strip().rstrip("`").strip()
    match   = re.search(r"(\[.*\])", cleaned, re.DOTALL)
    if not match:
        logger.warning(f"  [AI] {rule['name']}: no JSON array in response: {raw[:200]}")
        return []

    try:
        verdicts = json.loads(match.group(1))
    except json.JSONDecodeError as exc:
        logger.warning(f"  [AI] {rule['name']}: JSON parse error — {exc}: {raw[:200]}")
        return []

    if not isinstance(verdicts, list):
        return []

    violations = []
    for v in verdicts:
        if not isinstance(v, dict):
            continue
        if str(v.get("verdict", "pass")).strip().lower() != "fail":
            continue

        row_index = v.get("row_index", v.get("_row_index"))
        reason = str(v.get("reason", "")).strip()
        affected = v.get("affected_columns") or []

        if row_index is None or not reason:
            continue

        try:
            row_idx = int(row_index)
        except Exception:
            continue

        if row_idx < 0:
            continue

        violations.append({
            "row_index":        row_idx,
            "rule_id":          rule.get("id", ""),
            "rule_name":        rule.get("name", ""),
            "severity":         rule.get("severity", "medium"),
            "message":          reason,
            "affected_columns": affected if isinstance(affected, list) else [affected],
            "actual_values":    {},
        })

    if violations:
        logger.info(f"  [AI] {rule['name']}: {len(violations)} violation(s)")
    else:
        logger.debug(f"  [AI] {rule['name']}: clean")

    return violations


# ── Helpers ───────────────────────────────────────────────────────────────────

def _build_context(df: pd.DataFrame) -> str:
    parts = [f"Columns: {', '.join(df.columns.tolist())}"]
    for col in df.columns[:20]:
        samples = df[col].dropna().head(3).tolist()
        if samples:
            parts.append(f"{col}: {samples[0]}")
    return " | ".join(parts)


def _resolve_fn_key(rule_id: str, rule_name: str) -> str:
    m = re.search(r"r(\d{2})", rule_id.lower())
    if m:
        return f"r{m.group(1)}"
    name_map = {
        "crd": "r01", "etd gap": "r01",
        "clr not submitted": "r02", "clr submit": "r02",
        "pod mismatch": "r03",
        "inland transport": "r04", "missing inland": "r04",
        "multiple carrier": "r05", "multiple cbk": "r05",
        "late shipper": "r06",
        "missing etd": "r07",
        "missing atd": "r08",
        "isf not sent": "r09", "isf deadline": "r09",
        "last ocean etd": "r10",
        "si not carrier": "r11", "si accepted": "r11",
        "clr cbk sbk": "r12", "association mismatch": "r12",
        "sbk stuffed": "r13",
        "missing scac in si": "r14", "scac si": "r14",
        "scac mismatch": "r15",
        "booking without si": "r16", "cbk without si": "r16",
        "stc code": "r17", "ftz": "r17",
        "isf accepted before": "r18",
        "isf s1": "r19",
        "asn": "r20",
        "swb": "r21", "mandatory doc": "r21",
        "gate-in": "r22", "gate in": "r22",
        "sbk scac mismatch": "r23",
        "sbk missing scac": "r24",
        "cbk missing scac": "r25",
        "requested etd": "r26", "requested eta": "r26",
        "without carrier booking": "r27", "no cbk": "r27",
    }
    nl = rule_name.lower()
    for fragment, key in name_map.items():
        if fragment in nl:
            return key
    return ""


def _normalize_keywords(keywords: Any) -> List[str]:
    if isinstance(keywords, list):
        return [str(k).strip() for k in keywords if str(k).strip()]
    if keywords is None:
        return []
    raw = str(keywords).strip()
    if not raw:
        return []
    # Handle stringified list formats robustly.
    if raw.startswith("[") and raw.endswith("]"):
        raw = raw[1:-1]
    parts = [p.strip().strip("\"").strip("'") for p in raw.split(",")]
    return [p for p in parts if p]


def _is_rule_active(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return True
    text = str(value).strip().lower()
    if text in {"", "none", "null"}:
        return True
    if text in {"false", "0", "no", "off", "inactive"}:
        return False
    return True


def _resolve_columns(df: pd.DataFrame, keywords: List[str]) -> List[str]:
    """Three-tier column matching: exact → substring → token overlap."""
    if not keywords:
        return []
    col_index = {c.lower().strip(): c for c in df.columns}
    matched = []
    for kw in keywords:
        kl = kw.lower().strip()
        if kl in col_index:
            col = col_index[kl]
            if col not in matched:
                matched.append(col)
            continue
        found = False
        for cl, col in col_index.items():
            if kl in cl or cl in kl:
                if col not in matched:
                    matched.append(col)
                found = True
                break
        if found:
            continue
        kw_tokens = set(re.split(r"[\s_\-/]+", kl))
        for cl, col in col_index.items():
            if kw_tokens & set(re.split(r"[\s_\-/]+", cl)):
                if col not in matched:
                    matched.append(col)
                break
    return matched


def _stratified_sample(df: pd.DataFrame, n: int) -> pd.DataFrame:
    """
    Sample n rows, preferring rows that have the most non-null values.
    This ensures the AI sees populated rows rather than sparse ones.
    """
    scored = df.copy()
    scored["_completeness"] = df.notna().sum(axis=1)
    scored = scored.sort_values("_completeness", ascending=False)
    scored = scored.drop(columns=["_completeness"])
    # Take top half by completeness, then random from remainder
    top_n    = min(n, len(scored))
    top_half = scored.head(top_n // 2)
    rest     = scored.iloc[top_n // 2:]
    random_n = n - len(top_half)
    if random_n > 0 and len(rest) > 0:
        random_sample = rest.sample(min(random_n, len(rest)), random_state=42)
        return pd.concat([top_half, random_sample])
    return top_half


def _serialise_rows(df: pd.DataFrame, columns: List[str]) -> List[Dict]:
    rows = []
    for idx, row in df.iterrows():
        # Use row_index key expected by prompt + parser.
        entry: Dict[str, Any] = {"row_index": int(idx)}
        for col in columns:
            val = row.get(col)
            entry[col] = None if (val is None or (isinstance(val, float) and pd.isna(val))) else str(val)
        rows.append(entry)
    return rows


def _strip_timezones(df: pd.DataFrame) -> pd.DataFrame:
    """
    Fix the tz-naive/tz-aware clash seen in logs for CRD vs ETD gap check.
    Strips timezone info from all datetime columns so comparisons work.
    """
    df = df.copy()
    for col in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[col]):
            try:
                df[col] = df[col].dt.tz_localize(None)
            except TypeError:
                try:
                    df[col] = df[col].dt.tz_convert(None)
                except Exception:
                    pass
    return df