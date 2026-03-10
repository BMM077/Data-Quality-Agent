"""
DQ Agent — orchestrates: parse → rule engine → AI narrative (OpenRouter) → annotated Excel
"""

from __future__ import annotations
import json
from typing import Dict, Any, Optional
import pandas as pd
from loguru import logger

from core.openrouter import chat
from rules_engine.engine import RuleEngine
from output_generators.annotated_excel import AnnotatedExcelGenerator

SYSTEM_PROMPT = """You are LogiDQ, an expert data quality analyst specializing in 
logistics and supply chain operations (Maersk-style shipping & booking flows).

When summarizing data quality results:
- Be precise and quantitative
- Group issues by severity (Critical → High → Medium → Low)
- Highlight the most impactful problems first
- Suggest concrete corrective actions
- Use logistics domain language (SBK, CBK, CLR, ETD, ATD, SCAC, ISF, CRD, POD, etc.)
- Keep the tone professional and concise
- End with a Data Quality Score (0-100) with a one-line justification
"""


class DQAgent:
    def __init__(self):
        self._engine = RuleEngine()
        self._excel_gen = AnnotatedExcelGenerator()

    async def run(
        self,
        df: pd.DataFrame,
        job_id: str = "",
        progress_callback: Optional[Dict] = None,
        source_bytes: Optional[bytes] = None,
        source_filename: str = "",
    ) -> Dict[str, Any]:

        def _p(pct: int, msg: str):
            if progress_callback is not None:
                progress_callback["progress"] = pct
                progress_callback["message"] = msg

        _p(20, "Initializing rule engine...")
        await self._engine.initialize()

        _p(35, "Running 27 data quality validators...")
        engine_result = await self._engine.run(df)
        violations = engine_result["violations"]
        logger.info(f"Agent [{job_id}]: {len(violations)} violations found")

        _p(60, "Computing summary statistics...")
        summary = self._build_summary(df, violations, engine_result)

        _p(75, "Generating AI narrative via OpenRouter...")
        narrative = await self._generate_narrative(summary, violations)
        summary["ai_summary"] = narrative  # inject into summary for frontend

        _p(88, "Building annotated Excel report...")
        excel_b64 = self._excel_gen.generate(
            df,
            violations,
            summary,
            narrative,
            source_bytes=source_bytes,
            source_filename=source_filename,
        )

        _p(100, "Done")
        return {
            "total_violations": len(violations),
            "summary": summary,
            "violations": violations,
            "ai_narrative": narrative,
            "output_excel_b64": excel_b64,
        }

    # ── Summary ───────────────────────────────────────────────────────────────

    def _build_summary(self, df, violations, engine_result) -> Dict[str, Any]:
        sev = {"critical": 0, "high": 0, "medium": 0, "low": 0}
        rule_counts: Dict[str, int] = {}

        for v in violations:
            s = v.get("severity", "medium").lower()
            sev[s] = sev.get(s, 0) + 1
            rname = v.get("rule_name", "unknown")
            rule_counts[rname] = rule_counts.get(rname, 0) + 1

        violated_rows = len({v["row_index"] for v in violations})
        total = len(df)
        clean = total - violated_rows
        rate = round(violated_rows / total * 100, 1) if total else 0.0
        health = max(0, round(100 - rate))
        top_issues = sorted(rule_counts.items(), key=lambda x: -x[1])[:5]

        return {
            "total_rows": total,
            "total_violations": len(violations),
            "violated_rows": violated_rows,
            "clean_rows": clean,
            "violation_rate_pct": rate,
            "health_score": health,
            # Both variants for frontend compatibility
            "critical": sev["critical"],       "critical_count": sev["critical"],
            "high": sev["high"],               "high_count": sev["high"],
            "medium": sev["medium"],           "medium_count": sev["medium"],
            "low": sev["low"],                 "low_count": sev["low"],
            "rules_applied": engine_result.get("rules_applied", 0),
            "rules_triggered": engine_result.get("rules_triggered", []),
            "top_issues": [{"rule": r, "count": c} for r, c in top_issues],
            "ai_summary": "",   # filled after narrative
        }

    # ── AI Narrative ──────────────────────────────────────────────────────────

    async def _generate_narrative(self, summary: Dict, violations: list) -> str:
        sample = violations[:10]
        user_msg = f"""
DATA QUALITY ANALYSIS RESULTS
==============================
Rows analysed : {summary['total_rows']}
Violations    : {summary['total_violations']}
Violation rate: {summary['violation_rate_pct']}%

Severity breakdown:
  Critical : {summary['critical']}
  High     : {summary['high']}
  Medium   : {summary['medium']}
  Low      : {summary['low']}

Top issues (rule → count):
{json.dumps(summary['top_issues'], indent=2)}

Sample violations (first 10):
{json.dumps(sample, indent=2, default=str)}

Please provide:
1. Executive summary (2-3 sentences)
2. Critical issues needing immediate action
3. Pattern analysis across bookings/routes
4. Prioritized corrective actions
5. Data Quality Score (0-100) with justification
"""
        try:
            logger.info(f"Generating AI narrative for {summary['total_violations']} violations...")
            narrative = await chat(SYSTEM_PROMPT, user_msg, max_tokens=1500)
            logger.info("AI narrative generated successfully")
            return narrative
        except TimeoutError as e:
            logger.warning(f"AI narrative timed out: {e}")
            return (
                f"AI narrative generation timed out.\n\n"
                f"**Summary:** {summary['total_violations']} violations detected across "
                f"{summary['violated_rows']} rows ({summary['violation_rate_pct']}% violation rate).\n\n"
                f"**Health Score:** {summary['health_score']}/100\n\n"
                f"**Top Issues:**\n" + 
                "\n".join([f"- {issue['rule']}: {issue['count']} occurrences" 
                          for issue in summary['top_issues'][:5]])
            )
        except Exception as e:
            logger.error(f"AI narrative generation failed: {e}", exc_info=True)
            return (
                f"⚠️ AI narrative unavailable (error: {str(e)}).\n\n"
                f"**Summary:** {summary['total_violations']} violations detected across "
                f"{summary['violated_rows']} rows "
                f"({summary['violation_rate_pct']}% violation rate).\n\n"
                f"**Health Score:** {summary['health_score']}/100"
            )
