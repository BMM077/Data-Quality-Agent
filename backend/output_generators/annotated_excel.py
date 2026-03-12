"""
Annotated Excel Generator
Produces a colour-coded workbook with professional, readable formatting:
    - Original workbook preserved (all sheets/formatting)
    - Violated cells highlighted with muted, print-safe severity colours
    - Cell comments contain structured, human-readable error details
    - One dedicated column per rule appended to the right of data
      (header = rule name; cell = violation message for that row, blank if clean)
    - DQ Summary sheet with clean tabular layout
    - Violations Log sheet sorted by severity
"""

from __future__ import annotations
import base64
import io
from collections import defaultdict
from typing import List, Dict, Any, Optional

import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.styles import (
    PatternFill, Font, Alignment, Border, Side, GradientFill
)
from openpyxl.comments import Comment
from openpyxl.utils import get_column_letter
from loguru import logger


# ---------------------------------------------------------------------------
# Design tokens — muted, professional palette readable on screen and in print
# ---------------------------------------------------------------------------

FILL = {
    "critical": PatternFill("solid", fgColor="FFF2CECE"),
    "high":     PatternFill("solid", fgColor="FFFDE8D0"),
    "medium":   PatternFill("solid", fgColor="FFFFF9D6"),
    "low":      PatternFill("solid", fgColor="FFD6EAF8"),
}

SEV_FONT_COLOR = {
    "critical": "FFC0392B",
    "high":     "FFD35400",
    "medium":   "FF7D6608",
    "low":      "FF1A5276",
}

_CHROME_BG      = "FF1F2D3D"
_CHROME_FG      = "FFFFFFFF"
_ALT_ROW_BG     = "FFF7F9FC"
_ERROR_COL_BG   = "FFEAF0FB"
_SECTION_BG     = "FFE8EEF4"

_CHROME_FILL    = PatternFill("solid", fgColor=_CHROME_BG)
_ALT_FILL       = PatternFill("solid", fgColor=_ALT_ROW_BG)
_ERROR_HDR_FILL = PatternFill("solid", fgColor=_ERROR_COL_BG)
_SECTION_FILL   = PatternFill("solid", fgColor=_SECTION_BG)
_NO_FILL        = PatternFill(fill_type=None)

_THIN       = Side(style="thin", color="FFD0D7DE")
_BORDER     = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)
_BOTTOM_ONLY = Border(bottom=Side(style="thin", color="FF8A9BAD"))

def _hdr_font(size=10):
    return Font(name="Calibri", color=_CHROME_FG, bold=True, size=size)

def _err_hdr_font(size=9):
    """Compact bold font for the rule-name column headers."""
    return Font(name="Calibri", bold=True, size=size, color="FF1A3A5C")

def _body_font(bold=False, color="FF1A1A1A", size=10):
    return Font(name="Calibri", bold=bold, color=color, size=size)

def _mono_font(size=9):
    return Font(name="Courier New", size=size, color="FF2C3E50")

_CENTER  = Alignment(horizontal="center", vertical="center", wrap_text=False)
_LEFT    = Alignment(horizontal="left",   vertical="top",    wrap_text=True)
_LEFT_NW = Alignment(horizontal="left",   vertical="center", wrap_text=False)


# ---------------------------------------------------------------------------

class AnnotatedExcelGenerator:

    def generate(
        self,
        df: pd.DataFrame,
        violations: List[Dict],
        summary: Dict[str, Any],
        narrative: str,
        source_bytes: Optional[bytes] = None,
        source_filename: str = "",
    ) -> str:
        """Return base64-encoded annotated .xlsx file."""
        wb, data_ws = self._prepare_workbook(df, source_bytes, source_filename)

        for tab in ("DQ Summary", "Violations Log"):
            if tab in wb.sheetnames:
                del wb[tab]

        self._annotate_existing_sheet(data_ws, violations)

        ws_summary = wb.create_sheet("DQ Summary")
        self._write_summary(ws_summary, summary, narrative)

        ws_log = wb.create_sheet("Violations Log")
        self._write_violations_log(ws_log, violations)

        for sheet_name in ("DQ Summary", "Violations Log"):
            wb.move_sheet(sheet_name, offset=len(wb.sheetnames))

        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        return base64.b64encode(buf.read()).decode()

    # ── Workbook setup ──────────────────────────────────────────────────────

    def _prepare_workbook(self, df, source_bytes, source_filename):
        if source_bytes and source_filename.lower().endswith(
            (".xlsx", ".xlsm", ".xltx", ".xltm")
        ):
            try:
                wb = load_workbook(io.BytesIO(source_bytes))
                ws = self._select_data_sheet(wb)
                logger.info(f"Loaded original workbook. Annotating sheet: {ws.title!r}")
                return wb, ws
            except Exception as exc:
                logger.warning(f"Could not load original workbook ({exc}); rebuilding from DataFrame.")

        wb = Workbook()
        ws = wb.active
        ws.title = "Annotated Data"
        self._write_df_to_sheet(ws, df)
        logger.info("Built workbook from DataFrame (CSV or unsupported source).")
        return wb, ws

    def _select_data_sheet(self, wb):
        preferred = {"report", "sheet1", "data"}
        for name in wb.sheetnames:
            if name.lower() in preferred:
                return wb[name]
        return wb[wb.sheetnames[0]]

    def _write_df_to_sheet(self, ws, df: pd.DataFrame):
        for ci, col in enumerate(df.columns, 1):
            c = ws.cell(row=1, column=ci, value=col)
            c.fill      = _CHROME_FILL
            c.font      = _hdr_font()
            c.alignment = _CENTER
            c.border    = _BORDER
            ws.column_dimensions[get_column_letter(ci)].width = max(14, len(str(col)) + 4)
        ws.row_dimensions[1].height = 18

        for ri, (_, row) in enumerate(df.iterrows(), 2):
            fill = _ALT_FILL if ri % 2 == 0 else None
            for ci, col in enumerate(df.columns, 1):
                c = ws.cell(row=ri, column=ci, value=row[col])
                c.font   = _body_font()
                c.border = _BORDER
                if fill:
                    c.fill = fill

    # ── Data sheet annotation ───────────────────────────────────────────────

    def _annotate_existing_sheet(self, ws, violations: List[Dict]):
        """
        Highlights violated cells and appends one column per unique rule name.

        Column layout after the original data columns:
            | Rule A name | Rule B name | Rule C name | ...
        Each row cell under a rule column contains:
            - The violation message if that row violated that rule
            - Blank (empty) if the row is clean for that rule
        The cell is also filled with the severity colour so violations
        are immediately visible when scanning across columns.
        """
        # ── 1. Build header → column index map from row 1 ─────────────────
        header_to_col: Dict[str, int] = {}
        max_data_col = 0
        for ci in range(1, ws.max_column + 1):
            raw = ws.cell(row=1, column=ci).value
            if raw is not None:
                header_to_col[str(raw).strip()] = ci
                max_data_col = max(max_data_col, ci)

        sev_rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}

        # ── 2. Build lookup structures ─────────────────────────────────────

        # cell_violations[(row_idx, col_name)] = [(sev, rule_name, message), ...]
        cell_violations: Dict[tuple, list] = defaultdict(list)

        # rule_row_violations[rule_name][row_idx] = best (lowest rank) violation dict
        # We keep the worst-severity violation per (rule, row) for the error column.
        rule_row_violations: Dict[str, Dict[int, Dict]] = defaultdict(dict)

        # Ordered list of unique rule names (insertion order = severity order)
        seen_rules: Dict[str, None] = {}   # ordered set via dict keys

        for v in sorted(violations,
                        key=lambda x: sev_rank.get(x.get("severity", "low").lower(), 99)):
            rule_name = v.get("rule_name", "Unknown Rule")
            row_idx   = int(v["row_index"])

            seen_rules[rule_name] = None

            # Per-cell highlight index
            for col in v.get("affected_columns", []):
                cell_violations[(row_idx, str(col).strip())].append(
                    (v["severity"], rule_name, v["message"])
                )

            # Per-rule-per-row: keep highest severity violation (lowest rank)
            existing = rule_row_violations[rule_name].get(row_idx)
            if existing is None:
                rule_row_violations[rule_name][row_idx] = v
            else:
                if (sev_rank.get(v.get("severity", "low").lower(), 99) <
                        sev_rank.get(existing.get("severity", "low").lower(), 99)):
                    rule_row_violations[rule_name][row_idx] = v

        ordered_rules = list(seen_rules.keys())

        # ── 3. Highlight individual violated cells ─────────────────────────
        for (row_idx, col_name), viols in cell_violations.items():
            ci = header_to_col.get(col_name)
            if ci is None:
                continue
            excel_row = row_idx + 2

            worst_sev = min(
                viols,
                key=lambda x: sev_rank.get(x[0].lower(), 99)
            )[0].lower()

            cell = ws.cell(row=excel_row, column=ci)
            cell.fill   = FILL.get(worst_sev, FILL["low"])
            cell.border = _BORDER

            lines = []
            for sev, rule, msg in sorted(viols, key=lambda x: sev_rank.get(x[0].lower(), 99)):
                lines.append(f"[{sev.upper()}]  {rule}")
                lines.append(f"{msg}")
                lines.append("")
            comment_text = "\n".join(lines).rstrip()
            comment = Comment(comment_text, "LogiDQ")
            comment.width  = 340
            comment.height = min(60 + 50 * len(viols), 480)
            cell.comment = comment

        # ── 4. Append one column per rule ─────────────────────────────────
        #
        # Column index for the first error column
        first_err_col = max_data_col + 1

        for rule_offset, rule_name in enumerate(ordered_rules):
            col_idx    = first_err_col + rule_offset
            col_letter = get_column_letter(col_idx)

            # ── Header cell ────────────────────────────────────────────────
            hdr = ws.cell(row=1, column=col_idx, value=rule_name)
            hdr.fill      = _ERROR_HDR_FILL
            hdr.font      = _err_hdr_font()
            hdr.alignment = Alignment(
                horizontal="center", vertical="center",
                wrap_text=True
            )
            hdr.border    = _BORDER

            # Width: enough to read the rule name, capped so sheet stays usable
            rule_display_width = min(max(18, len(rule_name) // 2 + 6), 38)
            ws.column_dimensions[col_letter].width = rule_display_width
            ws.row_dimensions[1].height = max(
                ws.row_dimensions[1].height or 18,
                28   # taller header row to accommodate wrapped rule names
            )

            # ── Data cells ─────────────────────────────────────────────────
            row_viols = rule_row_violations[rule_name]   # row_idx -> violation

            # Determine the last data row from the sheet
            for row_idx, v in row_viols.items():
                excel_row = row_idx + 2
                sev       = v.get("severity", "low").lower()
                message   = v.get("message", "").strip()
                affected  = ", ".join(v.get("affected_columns", []))

                # Format: "message  [affected: col1, col2]"
                if affected:
                    cell_text = f"{message}  [cols: {affected}]"
                else:
                    cell_text = message

                c = ws.cell(row=excel_row, column=col_idx, value=cell_text)
                c.fill      = FILL.get(sev, FILL["low"])
                c.font      = Font(
                    name="Calibri", size=9,
                    color=SEV_FONT_COLOR.get(sev, "FF1A1A1A")
                )
                c.alignment = _LEFT
                c.border    = _BORDER

                # Expand row height if this cell has more text than existing height
                line_count  = max(1, cell_text.count("\n") + 1)
                needed_h    = max(16, min(line_count * 14, 120))
                current_h   = ws.row_dimensions[excel_row].height or 16
                ws.row_dimensions[excel_row].height = max(current_h, needed_h)

        # ── 5. Freeze panes at column A row 2 so headers stay visible ──────
        ws.freeze_panes = "A2"

        logger.info(
            f"Annotated sheet: {len(ordered_rules)} rule column(s) appended "
            f"({', '.join(ordered_rules[:5])}{'...' if len(ordered_rules) > 5 else ''})"
        )

    # ── DQ Summary sheet ────────────────────────────────────────────────────

    def _write_summary(self, ws, summary: Dict, narrative: str):
        ws.sheet_view.showGridLines = False

        ws.column_dimensions["A"].width = 34
        ws.column_dimensions["B"].width = 22
        ws.column_dimensions["C"].width = 18

        ws.merge_cells("A1:C1")
        t = ws["A1"]
        t.value     = "LogiDQ  —  Data Quality Report"
        t.fill      = _CHROME_FILL
        t.font      = _hdr_font(size=13)
        t.alignment = _CENTER
        t.border    = _BOTTOM_ONLY
        ws.row_dimensions[1].height = 28

        self._summary_section_header(ws, row=2, label="Overview")

        overview_rows = [
            ("Total Rows Analysed",    summary.get("total_rows", 0)),
            ("Total Violations",       summary.get("total_violations", 0)),
            ("Rows with Violations",   summary.get("violated_rows", 0)),
            ("Clean Rows",             summary.get("clean_rows", 0)),
            ("Violation Rate",         f'{summary.get("violation_rate_pct", 0):.1f}%'),
            ("Rules Applied",          summary.get("rules_applied", 0)),
        ]
        next_row = self._summary_kv_block(ws, start_row=3, rows=overview_rows)

        next_row += 1
        self._summary_section_header(ws, row=next_row, label="Severity Breakdown")
        next_row += 1

        sev_data = [
            ("Critical", summary.get("critical_count", summary.get("critical", 0)), "critical"),
            ("High",     summary.get("high_count",     summary.get("high",     0)), "high"),
            ("Medium",   summary.get("medium_count",   summary.get("medium",   0)), "medium"),
            ("Low",      summary.get("low_count",      summary.get("low",      0)), "low"),
        ]
        for label, count, sev in sev_data:
            lc = ws.cell(row=next_row, column=1, value=label)
            lc.font      = Font(name="Calibri", bold=True, size=10, color=SEV_FONT_COLOR[sev])
            lc.fill      = FILL[sev]
            lc.alignment = _LEFT_NW
            lc.border    = _BORDER

            vc = ws.cell(row=next_row, column=2, value=count)
            vc.font      = Font(name="Calibri", bold=True, size=10, color=SEV_FONT_COLOR[sev])
            vc.fill      = FILL[sev]
            vc.alignment = _CENTER
            vc.border    = _BORDER

            ws.cell(row=next_row, column=3).border = _BORDER
            ws.row_dimensions[next_row].height = 16
            next_row += 1

        top_issues = summary.get("top_issues", [])
        if top_issues:
            next_row += 1
            self._summary_section_header(ws, row=next_row, label="Top Issues by Frequency")
            next_row += 1

            for ci, label in enumerate(("Rule", "Occurrences"), 1):
                c = ws.cell(row=next_row, column=ci, value=label)
                c.fill      = PatternFill("solid", fgColor="FF2C3E50")
                c.font      = _hdr_font(size=9)
                c.alignment = _CENTER
                c.border    = _BORDER
            next_row += 1

            for issue in top_issues:
                rc = ws.cell(row=next_row, column=1, value=issue.get("rule", ""))
                rc.font      = _body_font()
                rc.alignment = _LEFT_NW
                rc.border    = _BORDER

                cc = ws.cell(row=next_row, column=2, value=issue.get("count", 0))
                cc.font      = _body_font(bold=True)
                cc.alignment = _CENTER
                cc.border    = _BORDER

                ws.cell(row=next_row, column=3).border = _BORDER
                ws.row_dimensions[next_row].height = 16
                next_row += 1

        next_row += 1
        self._summary_section_header(ws, row=next_row, label="Analysis Summary")
        next_row += 1

        ws.merge_cells(f"A{next_row}:C{next_row + 20}")
        nc = ws.cell(row=next_row, column=1, value=narrative)
        nc.font      = Font(name="Calibri", size=10, color="FF1A1A1A")
        nc.alignment = _LEFT
        nc.border    = _BORDER
        ws.row_dimensions[next_row].height = 260

    def _summary_section_header(self, ws, row: int, label: str):
        ws.merge_cells(f"A{row}:C{row}")
        c = ws.cell(row=row, column=1, value=label.upper())
        c.fill      = _SECTION_FILL
        c.font      = Font(name="Calibri", bold=True, size=9,
                           color="FF2C3E50", italic=False)
        c.alignment = _LEFT_NW
        c.border    = _BOTTOM_ONLY
        ws.row_dimensions[row].height = 15

    def _summary_kv_block(self, ws, start_row: int, rows: list) -> int:
        for i, (label, value) in enumerate(rows):
            ri = start_row + i
            lc = ws.cell(row=ri, column=1, value=label)
            lc.font      = _body_font()
            lc.alignment = _LEFT_NW
            lc.border    = _BORDER

            vc = ws.cell(row=ri, column=2, value=value)
            vc.font      = _body_font(bold=True)
            vc.alignment = _CENTER
            vc.border    = _BORDER

            ws.cell(row=ri, column=3).border = _BORDER
            ws.row_dimensions[ri].height = 16

        return start_row + len(rows)

    # ── Violations Log sheet ─────────────────────────────────────────────────

    def _write_violations_log(self, ws, violations: List[Dict]):
        ws.sheet_view.showGridLines = False

        col_specs = [
            ("Row",              10),
            ("Severity",         13),
            ("Rule",             36),
            ("Message",          62),
            ("Affected Columns", 30),
            ("Actual Values",    42),
        ]

        for ci, (header, width) in enumerate(col_specs, 1):
            c = ws.cell(row=1, column=ci, value=header)
            c.fill      = _CHROME_FILL
            c.font      = _hdr_font()
            c.alignment = _CENTER
            c.border    = _BORDER
            ws.column_dimensions[get_column_letter(ci)].width = width
        ws.row_dimensions[1].height = 18

        sev_rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}
        sorted_v = sorted(
            violations,
            key=lambda x: (
                sev_rank.get(x.get("severity", "low").lower(), 99),
                x.get("rule_name", ""),
            )
        )

        for ri, v in enumerate(sorted_v, 2):
            sev        = v.get("severity", "low").lower()
            fill       = FILL.get(sev, FILL["low"])
            font_color = SEV_FONT_COLOR.get(sev, "FF1A1A1A")

            row_idx = v.get("row_index", "")
            if isinstance(row_idx, int):
                row_label = "N/A" if row_idx < 0 else str(row_idx + 2)
            else:
                row_label = str(row_idx)

            actual_vals = v.get("actual_values", {})
            actual_str  = "  |  ".join(
                f"{k}: {val}" for k, val in actual_vals.items()
            ) if isinstance(actual_vals, dict) else str(actual_vals)

            row_data = [
                row_label,
                v.get("severity", "").upper(),
                v.get("rule_name", ""),
                v.get("message", ""),
                ", ".join(v.get("affected_columns", [])),
                actual_str,
            ]

            for ci, val in enumerate(row_data, 1):
                c = ws.cell(row=ri, column=ci, value=val)
                c.border = _BORDER

                if ci == 2:
                    c.fill      = fill
                    c.font      = Font(name="Calibri", bold=True, size=9, color=font_color)
                    c.alignment = _CENTER
                elif ci in (4, 6):
                    c.font      = _body_font(size=9)
                    c.alignment = _LEFT
                    c.fill      = _ALT_FILL if ri % 2 == 0 else _NO_FILL
                else:
                    c.font      = _body_font(size=9)
                    c.alignment = _LEFT_NW
                    c.fill      = _ALT_FILL if ri % 2 == 0 else _NO_FILL

            ws.row_dimensions[ri].height = 16

        ws.freeze_panes = "A2"
        ws.auto_filter.ref = f"A1:{get_column_letter(len(col_specs))}1"