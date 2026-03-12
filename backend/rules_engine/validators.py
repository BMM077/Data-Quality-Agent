"""
Rule Validators — deterministic Python checks for all 27 DQ rules.
Each validator: (df, rule) -> List[violation_dict]
The DQ agent calls these after semantic rule selection.
"""

from __future__ import annotations
import pandas as pd
from datetime import datetime
from typing import List, Dict, Any, Optional
from loguru import logger


# ── Utilities ─────────────────────────────────────────────────────────────────

def _find_col(df: pd.DataFrame, keywords: List[str]) -> Optional[str]:
    """Fuzzy-match the best column given a list of keyword hints."""
    cols = {c.lower().strip(): c for c in df.columns}
    for kw in keywords:
        kl = kw.lower().strip()
        if kl in cols:
            return cols[kl]
        for cl, co in cols.items():
            if kl in cl or cl in kl:
                return co
    return None


def _to_date(val) -> Optional[datetime]:
    if val is None:
        return None
    if isinstance(val, float) and pd.isna(val):
        return None
    if isinstance(val, datetime):
        return val
    try:
        return pd.to_datetime(val)
    except Exception:
        return None


def _empty(val) -> bool:
    if val is None:
        return True
    if isinstance(val, float) and pd.isna(val):
        return True
    return str(val).strip().lower() in {"", "none", "nan", "n/a", "null", "-", "na"}


def _viol(idx, rule, msg, cols, vals) -> Dict:
    return {
        "row_index": int(idx),
        "rule_id": rule["id"],
        "rule_name": rule["name"],
        "severity": rule.get("severity", "medium"),
        "message": msg,
        "affected_columns": cols,
        "actual_values": {k: str(v) for k, v in vals.items() if not _empty(v)},
    }


def _warn_missing(rule, missing_cols: List[str], msg: str) -> Dict:
    """Create a warning-level violation without tying to a specific row."""
    return {
        "row_index": -1,
        "rule_id": rule.get("id", ""),
        "rule_name": rule.get("name", ""),
        "severity": "low",
        "message": msg,
        "affected_columns": missing_cols,
        "actual_values": {},
    }


NOW = datetime.utcnow()


# ── 1. CRD vs First ETD Gap ───────────────────────────────────────────────────
def r01(df, rule):
    out = []
    crd = _find_col(df, ["CRD", "Cargo Ready Date", "cargo_ready_date"])
    etd = _find_col(df, ["First ETD", "ETD", "Requested ETD", "etd"])
    if not crd or not etd:
        return out
    for i, row in df.iterrows():
        c, e = _to_date(row.get(crd)), _to_date(row.get(etd))
        if c and e:
            gap = (e - c).days
            if gap <= 4:
                out.append(_viol(i, rule,
                    f"CRD-ETD gap is {gap} day(s) — minimum 4 required. CRD={c.date()}, ETD={e.date()}",
                    [crd, etd], {crd: row[crd], etd: row[etd]}))
    return out


# ── 2. ETD Passed but CLR Not Submitted ──────────────────────────────────────
def r02(df, rule):
    out = []
    etd = _find_col(df, ["ETD", "First ETD", "Last Ocean ETD"])
    clr = _find_col(df, ["CLR Status", "CLR", "clr_status", "CLR Submitted"])
    if not etd or not clr:
        return out
    for i, row in df.iterrows():
        e = _to_date(row.get(etd))
        if e and e < NOW:
            if _empty(row.get(clr)) or str(row.get(clr, "")).strip().lower() in \
               {"pending", "not submitted", "not sent"}:
                out.append(_viol(i, rule,
                    f"ETD {e.date()} has passed but CLR not submitted (status: '{row.get(clr, 'empty')}').",
                    [etd, clr], {etd: row[etd], clr: row[clr]}))
    return out


# ── 3. SBK POD Mismatch with CBK POD ─────────────────────────────────────────
def r03(df, rule):
    out = []
    sbk = _find_col(df, ["Port of Discharge - SBK", "POD SBK", "SBK POD"])
    cbk = _find_col(df, ["Last POD", "POD CBK", "CBK POD", "Port of Discharge"])
    if not sbk or not cbk or sbk == cbk:
        return out
    for i, row in df.iterrows():
        sv, cv = str(row.get(sbk, "")).strip().lower(), str(row.get(cbk, "")).strip().lower()
        if sv and cv and sv != "nan" and cv != "nan" and sv != cv:
            out.append(_viol(i, rule,
                f"POD mismatch — SBK POD '{row[sbk]}' ≠ CBK POD '{row[cbk]}'.",
                [sbk, cbk], {sbk: row[sbk], cbk: row[cbk]}))
    return out


# ── 4. Missing Inland Transport Legs ─────────────────────────────────────────
def r04(df, rule):
    out = []
    ttype = _find_col(df, ["Transport Type", "transport_type", "Transport Mode"])
    inland = _find_col(df, ["Inland Leg", "Inland Transport", "Barge Leg", "inland_leg"])
    if not ttype:
        return out
    door_types = {"port-to-door", "door-to-door", "p2d", "d2d"}
    for i, row in df.iterrows():
        tt = str(row.get(ttype, "")).strip().lower()
        if any(d in tt for d in door_types):
            if not inland or _empty(row.get(inland)):
                out.append(_viol(i, rule,
                    f"Transport type '{row[ttype]}' requires inland/barge leg but none found.",
                    [ttype] + ([inland] if inland else []),
                    {ttype: row[ttype]}))
    return out


# ── 5. Multiple Carrier Bookings for One SBK ─────────────────────────────────
def r05(df, rule):
    out = []
    sbk_col = _find_col(df, ["Shipper Booking Number", "SBK Number", "SBK"])
    cbk_col = _find_col(df, ["CBK", "Carrier Booking", "CBK Number"])
    status_col = _find_col(df, ["SBK Status", "Order Booking Status", "Status"])
    if not sbk_col or not cbk_col:
        return out
    grp = df.groupby(sbk_col)[cbk_col].nunique()
    multi = grp[grp > 1].index
    for i, row in df.iterrows():
        if row.get(sbk_col) in multi:
            st = str(row.get(status_col, "")).lower() if status_col else ""
            if "partial" in st or True:  # flag all rows with multi-CBK SBK
                out.append(_viol(i, rule,
                    f"SBK '{row[sbk_col]}' is linked to multiple CBKs.",
                    [sbk_col, cbk_col], {sbk_col: row[sbk_col], cbk_col: row[cbk_col]}))
    return out


# ── 6. Late Shipper Booking Creation ─────────────────────────────────────────
def r06(df, rule):
    out = []
    booked = _find_col(df, [
        "Booking submission Date",
        "Booking Date",
        "Order Booking Date",
        "SBK Booked Date",
        "Booking Confirmed Date",
    ])
    crd = _find_col(df, ["CRD", "Cargo Ready Date"])
    if not booked or not crd:
        missing = [c for c in ["Booking submission Date", "Cargo Ready Date (CRD)"] if (c == "Booking submission Date" and not booked) or (c == "Cargo Ready Date (CRD)" and not crd)]
        out.append(_warn_missing(rule, missing, "Booking submission Date vs CRD check skipped due to missing column(s)."))
        return out
    for i, row in df.iterrows():
        b, c = _to_date(row.get(booked)), _to_date(row.get(crd))
        if b and c:
            #deadline = c + pd.Timedelta(days=7)
            diff = (c - b).days
            if diff < 7:
                out.append(_viol(i, rule,
                    f"Booking submission Date {b.date()} — {diff} day(s) before CRD {c.date()} (min 7 allowed).",
                    [booked, crd], {booked: row[booked], crd: row[crd]}))
    return out


# ── 7. Missing ETD for Confirmed CBK ─────────────────────────────────────────
def r07(df, rule):
    out = []
    status = _find_col(df, ["CBK Status", "Order Booking Status", "SBK Status"])
    etd = _find_col(df, ["ETD", "First ETD"])
    if not status or not etd:
        return out
    for i, row in df.iterrows():
        st = str(row.get(status, "")).strip().lower()
        if "confirmed" in st or "accepted" in st:
            if _empty(row.get(etd)):
                out.append(_viol(i, rule,
                    f"CBK status is '{row[status]}' but ETD is missing.",
                    [status, etd], {status: row[status], etd: row.get(etd)}))
    return out


# ── 8. Missing ATD for Confirmed CBK ─────────────────────────────────────────
def r08(df, rule):
    out = []
    status = _find_col(df, ["CBK Status", "Order Booking Status", "SBK Status"])
    atd = _find_col(df, ["ATD", "Actual Time of Departure"])
    etd = _find_col(df, ["ETD", "First ETD"])
    if not status:
        return out
    for i, row in df.iterrows():
        st = str(row.get(status, "")).strip().lower()
        if "confirmed" in st or "accepted" in st:
            etd_val = _to_date(row.get(etd)) if etd else None
            atd_val = row.get(atd) if atd else None
            if _empty(atd_val) and etd_val and etd_val < NOW:
                out.append(_viol(i, rule,
                    f"Confirmed CBK — ETD {etd_val.date()} has passed but ATD is missing.",
                    [status] + ([atd] if atd else []) + ([etd] if etd else []),
                    {status: row[status]}))
    return out


# ── 9. ISF Not Sent Before Deadline ──────────────────────────────────────────
def r09(df, rule):
    out = []
    isf = _find_col(df, ["ISF Status", "ISF", "ISF Sent"])
    etd = _find_col(df, ["ETD", "First ETD"])
    if not isf or not etd:
        return out
    for i, row in df.iterrows():
        e = _to_date(row.get(etd))
        if e:
            deadline = e - pd.Timedelta(days=1)
            isf_val = str(row.get(isf, "")).strip().lower()
            if deadline < NOW and isf_val in {"", "none", "nan", "not sent", "pending"}:
                out.append(_viol(i, rule,
                    f"ISF not sent before ETD−1 day deadline ({deadline.date()}).",
                    [isf, etd], {isf: row[isf], etd: row[etd]}))
    return out


# ── 10. Missing Last Ocean ETD ────────────────────────────────────────────────
def r10(df, rule):
    out = []
    col = _find_col(df, ["Last Ocean ETD", "Ocean ETD"])
    if not col:
        return out
    for i, row in df.iterrows():
        if _empty(row.get(col)):
            out.append(_viol(i, rule,
                "Last Ocean ETD is missing.",
                [col], {col: row.get(col)}))
    return out


# ── 11. SI Not Carrier Accepted Before ETD ───────────────────────────────────
def r11(df, rule):
    out = []
    si = _find_col(df, ["SI Status", "Shipping Instruction Status"])
    etd = _find_col(df, ["ETD", "First ETD"])
    if not si or not etd:
        return out
    for i, row in df.iterrows():
        e = _to_date(row.get(etd))
        si_val = str(row.get(si, "")).strip().lower()
        if e and e < NOW and "sent" in si_val and "accepted" not in si_val:
            out.append(_viol(i, rule,
                f"SI status is '{row[si]}' — not Carrier Accepted before ETD {e.date()}.",
                [si, etd], {si: row[si], etd: row[etd]}))
    return out


# ── 12. CLR–CBK–SBK Association Mismatch ─────────────────────────────────────
def r12(df, rule):
    out = []
    clr_sbk = _find_col(df, [
        "CLR SBK",
        "CLR Shipper Booking",
        "CLR SBK Number",
        "CLR SBK Association",
        "CLR-SBK Association",
        "CLR Shipper Booking Number",
    ])
    sbk = _find_col(df, [
        "Shipper Booking Number",
        "SBK Number",
        "SBK",
        "SBK ID",
    ])
    cbk = _find_col(df, ["CBK", "Carrier Booking Number"])
    if not clr_sbk or not sbk:
        missing = []
        if not clr_sbk:
            missing.append("CLR SBK Association")
        if not sbk:
            missing.append("SBK Number")
        out.append(_warn_missing(rule, missing, "SBK-CLR association check skipped due to missing column(s)."))
        return out
    for i, row in df.iterrows():
        cs = str(row.get(clr_sbk, "")).strip()
        s = str(row.get(sbk, "")).strip()
        if cs and s and cs.lower() != s.lower():
            out.append(_viol(i, rule,
                f"CLR references SBK '{cs}' but row SBK is '{s}' — association mismatch.",
                [clr_sbk, sbk], {clr_sbk: cs, sbk: s}))
    return out


# ── 13. SBK Stuffed but CLR Not Stuffed ──────────────────────────────────────
def r13(df, rule):
    out = []
    sbk_state = _find_col(df, ["SBK State", "SBK Status"])
    clr_state = _find_col(df, ["CLR State", "CLR Status"])
    if not sbk_state or not clr_state:
        return out
    for i, row in df.iterrows():
        ss = str(row.get(sbk_state, "")).strip().lower()
        cs = str(row.get(clr_state, "")).strip().lower()
        if ss == "stuffed" and cs != "stuffed":
            out.append(_viol(i, rule,
                f"SBK is Stuffed but CLR state is '{row[clr_state]}' — should also be Stuffed.",
                [sbk_state, clr_state], {sbk_state: row[sbk_state], clr_state: row[clr_state]}))
    return out


# ── 14. Missing SCAC Code in SI ───────────────────────────────────────────────
def r14(df, rule):
    out = []
    si_status = _find_col(df, ["SI Status", "Shipping Instruction Status"])
    scac = _find_col(df, ["SCAC", "SCAC Code", "Carrier SCAC"])
    if not si_status or not scac:
        return out
    threshold = {"sent", "accepted", "carrier accepted", "submitted"}
    for i, row in df.iterrows():
        st = str(row.get(si_status, "")).strip().lower()
        if any(t in st for t in threshold):
            if _empty(row.get(scac)):
                out.append(_viol(i, rule,
                    f"SI status '{row[si_status]}' but SCAC code is missing.",
                    [si_status, scac], {si_status: row[si_status]}))
    return out


# ── 15. SCAC Mismatch Between SI and CBK ─────────────────────────────────────
def r15(df, rule):
    out = []
    si_scac = _find_col(df, ["SI SCAC", "SCAC SI"])
    cbk_scac = _find_col(df, ["CBK SCAC", "SCAC CBK", "SCAC", "SCAC Code"])
    if not si_scac or not cbk_scac or si_scac == cbk_scac:
        return out
    for i, row in df.iterrows():
        sv = str(row.get(si_scac, "")).strip().upper()
        cv = str(row.get(cbk_scac, "")).strip().upper()
        if sv and cv and sv != "NAN" and cv != "NAN" and sv != cv:
            out.append(_viol(i, rule,
                f"SCAC mismatch — SI: '{sv}' vs CBK: '{cv}'.",
                [si_scac, cbk_scac], {si_scac: sv, cbk_scac: cv}))
    return out


# ── 16. Carrier Booking Without SI ───────────────────────────────────────────
def r16(df, rule):
    out = []
    cbk_status = _find_col(df, ["CBK Status", "Order Booking Status"])
    si_col = _find_col(df, ["SI Number", "SI", "SI Status", "Shipping Instruction"])
    if not cbk_status or not si_col:
        return out
    threshold = {"carrier accepted", "confirmed", "accepted"}
    for i, row in df.iterrows():
        st = str(row.get(cbk_status, "")).strip().lower()
        if any(t in st for t in threshold):
            if _empty(row.get(si_col)):
                out.append(_viol(i, rule,
                    f"CBK status '{row[cbk_status]}' but no SI linked.",
                    [cbk_status, si_col], {cbk_status: row[cbk_status]}))
    return out


# ── 17. STC Code FTZ Validation ───────────────────────────────────────────────
def r17(df, rule):
    out = []
    stc = _find_col(df, ["STC Code", "STC"])
    pod = _find_col(df, ["Place Of Delivery", "Place of Delivery - SBK", "Delivery Place"])
    if not stc or not pod:
        return out
    ftz_zones = {"ftz", "free trade", "free zone", "bonded"}
    for i, row in df.iterrows():
        pod_val = str(row.get(pod, "")).strip().lower()
        stc_val = str(row.get(stc, "")).strip()
        is_ftz = any(z in pod_val for z in ftz_zones)
        if is_ftz and _empty(stc_val):
            out.append(_viol(i, rule,
                f"Delivery to FTZ location '{row[pod]}' but STC code is missing.",
                [stc, pod], {stc: stc_val, pod: row[pod]}))
    return out


# ── 18. ISF Accepted Before ETD−3 Days ───────────────────────────────────────
def r18(df, rule):
    out = []
    isf_accepted = _find_col(df, ["ISF Accepted Date", "ISF Acceptance", "ISF Accepted"])
    etd = _find_col(df, ["ETD", "First ETD"])
    if not isf_accepted or not etd:
        return out
    for i, row in df.iterrows():
        e = _to_date(row.get(etd))
        ia = _to_date(row.get(isf_accepted))
        if e and ia:
            if ia > (e - pd.Timedelta(days=3)):
                out.append(_viol(i, rule,
                    f"ISF accepted {ia.date()} — must be before ETD−3 ({(e - pd.Timedelta(days=3)).date()}).",
                    [isf_accepted, etd], {isf_accepted: row[isf_accepted], etd: row[etd]}))
    return out


# ── 19. ISF S1 Status Before ETD−1 Day ───────────────────────────────────────
def r19(df, rule):
    out = []
    isf_status = _find_col(df, ["ISF Status", "ISF"])
    etd = _find_col(df, ["ETD", "First ETD"])
    if not isf_status or not etd:
        return out
    for i, row in df.iterrows():
        e = _to_date(row.get(etd))
        if e:
            deadline = e - pd.Timedelta(days=1)
            if deadline < NOW:
                sv = str(row.get(isf_status, "")).strip().lower()
                if "s1" not in sv and "accepted" not in sv:
                    out.append(_viol(i, rule,
                        f"ISF has not reached S1 status before ETD−1 ({deadline.date()}). Current: '{row[isf_status]}'.",
                        [isf_status, etd], {isf_status: row[isf_status], etd: row[etd]}))
    return out


# ── 20. ASN Acknowledgement Missing ──────────────────────────────────────────
def r20(df, rule):
    out = []
    clr_state = _find_col(df, ["CLR State", "CLR Status"])
    asn = _find_col(df, ["ASN Acknowledgement", "ASN Ack", "ASN"])
    incoterm = _find_col(df, ["Incoterm", "Incoterms"])
    if not clr_state or not asn:
        return out
    for i, row in df.iterrows():
        cs = str(row.get(clr_state, "")).strip().lower()
        inc = str(row.get(incoterm, "")).strip().upper() if incoterm else ""
        if cs == "stuffed" and inc in {"EXW", "FOB"}:
            if _empty(row.get(asn)):
                out.append(_viol(i, rule,
                    f"CLR Stuffed with Incoterm '{inc}' — ASN acknowledgement missing.",
                    [clr_state, asn] + ([incoterm] if incoterm else []),
                    {clr_state: row[clr_state], incoterm: inc}))
    return out


# ── 21. Mandatory Docs Missing for SWB Workorder ─────────────────────────────
def r21(df, rule):
    out = []
    wo_type = _find_col(df, ["Workorder Type", "Work Order Type", "WO Type"])
    docs = _find_col(df, ["Documents", "Mandatory Documents", "Doc Status"])
    if not wo_type or not docs:
        return out
    for i, row in df.iterrows():
        wt = str(row.get(wo_type, "")).strip().lower()
        if "swb" in wt or "sea waybill" in wt:
            if _empty(row.get(docs)):
                out.append(_viol(i, rule,
                    f"SWB workorder missing mandatory documents.",
                    [wo_type, docs], {wo_type: row[wo_type]}))
    return out


# ── 22. Missing Gate-In Date Before ETD ──────────────────────────────────────
def r22(df, rule):
    out = []
    gate_in = _find_col(df, ["Gate-In Date", "Gate In Date", "Gate In", "GateIn"])
    etd = _find_col(df, ["ETD", "First ETD"])
    if not gate_in or not etd:
        return out
    for i, row in df.iterrows():
        e = _to_date(row.get(etd))
        if e:
            deadline = e - pd.Timedelta(days=1)
            if deadline < NOW and _empty(row.get(gate_in)):
                out.append(_viol(i, rule,
                    f"Gate-In date missing — ETD−1 ({deadline.date()}) has passed.",
                    [gate_in, etd], {etd: row[etd]}))
    return out


# ── 23. SBK SCAC Mismatch with CBK ───────────────────────────────────────────
def r23(df, rule):
    out = []
    sbk_scac = _find_col(df, ["SBK SCAC", "SCAC SBK"])
    cbk_scac = _find_col(df, ["CBK SCAC", "SCAC CBK", "SCAC Code"])
    if not sbk_scac or not cbk_scac or sbk_scac == cbk_scac:
        return out
    for i, row in df.iterrows():
        sv = str(row.get(sbk_scac, "")).strip().upper()
        cv = str(row.get(cbk_scac, "")).strip().upper()
        if sv and cv and sv not in {"", "NAN"} and cv not in {"", "NAN"} and sv != cv:
            out.append(_viol(i, rule,
                f"SBK SCAC '{sv}' ≠ CBK SCAC '{cv}'.",
                [sbk_scac, cbk_scac], {sbk_scac: sv, cbk_scac: cv}))
    return out


# ── 24. SBK Missing SCAC ─────────────────────────────────────────────────────
def r24(df, rule):
    out = []
    sbk = _find_col(df, ["Shipper Booking Number", "SBK Number"])
    scac = _find_col(df, ["SCAC", "SCAC Code", "SBK SCAC"])
    if not scac:
        return out
    for i, row in df.iterrows():
        if _empty(row.get(scac)):
            out.append(_viol(i, rule,
                f"SBK '{row.get(sbk, i)}' is missing SCAC code.",
                [scac], {}))
    return out


# ── 25. CBK Missing SCAC ─────────────────────────────────────────────────────
def r25(df, rule):
    out = []
    cbk = _find_col(df, ["CBK", "Carrier Booking Number"])
    scac = _find_col(df, ["CBK SCAC", "SCAC", "SCAC Code"])
    status = _find_col(df, ["CBK Status", "Order Booking Status"])
    if not scac or not status:
        return out
    for i, row in df.iterrows():
        st = str(row.get(status, "")).lower()
        if "accepted" in st or "confirmed" in st:
            if _empty(row.get(scac)):
                out.append(_viol(i, rule,
                    f"CBK '{row.get(cbk, i)}' accepted but SCAC is missing.",
                    [scac, status], {status: row[status]}))
    return out


# ── 26. Missing Requested ETD or ETA ─────────────────────────────────────────
def r26(df, rule):
    out = []
    req_etd = _find_col(df, ["Requested ETD", "Req ETD"])
    req_eta = _find_col(df, ["Requested ETA", "Req ETA"])
    if not req_etd and not req_eta:
        return out
    for i, row in df.iterrows():
        missing = []
        if req_etd and _empty(row.get(req_etd)):
            missing.append("Requested ETD")
        if req_eta and _empty(row.get(req_eta)):
            missing.append("Requested ETA")
        if missing:
            out.append(_viol(i, rule,
                f"Missing field(s): {', '.join(missing)}.",
                [c for c in [req_etd, req_eta] if c], {}))
    return out


# ── 27. SBK Without Carrier Booking (CRD−15 days) ────────────────────────────
def r27(df, rule):
    out = []
    crd = _find_col(df, ["CRD", "Cargo Ready Date"])
    cbk = _find_col(df, [
        "CBK",
        "Carrier Booking Number",
        "CBK Number",
        "Carrier Booking ID",
        "CBK ID",
        "Carrier Booking Id",
    ])
    cbk_status = _find_col(df, ["CBK Status", "Order Booking Status"])
    if not crd or not cbk:
        missing = []
        if not crd:
            missing.append("CRD")
        if not cbk:
            missing.append("CBK")
        out.append(_warn_missing(rule, missing, "SBK without carrier booking check skipped due to missing column(s)."))
        return out
    for i, row in df.iterrows():
        c = _to_date(row.get(crd))
        if c:
            days_to_crd = (c - NOW).days
            if days_to_crd <= 15:
                cbk_val = row.get(cbk) if cbk else None
                if _empty(cbk_val):
                    out.append(_viol(i, rule,
                        f"CRD is {c.date()} ({days_to_crd} days away) but CBK is missing.",
                        [crd] + ([cbk] if cbk else []),
                        {crd: row[crd], **({"CBK": row[cbk]} if cbk and not _empty(row.get(cbk)) else {})}))
    return out


# ── Registry: maps rule_id prefix to validator function ──────────────────────
VALIDATOR_MAP = {
    "r01": r01, "r02": r02, "r03": r03, "r04": r04, "r05": r05,
    "r06": r06, "r07": r07, "r08": r08, "r09": r09, "r10": r10,
    "r11": r11, "r12": r12, "r13": r13, "r14": r14, "r15": r15,
    "r16": r16, "r17": r17, "r18": r18, "r19": r19, "r20": r20,
    "r21": r21, "r22": r22, "r23": r23, "r24": r24, "r25": r25,
    "r26": r26, "r27": r27,
}
