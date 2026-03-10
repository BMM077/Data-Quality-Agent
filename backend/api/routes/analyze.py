"""Analysis Routes — fetch by report ID or upload Excel."""

from __future__ import annotations
import asyncio, re, uuid
from typing import Optional
from fastapi import APIRouter, HTTPException, UploadFile, File, BackgroundTasks
from loguru import logger

from core.models import AnalyzeReportRequest
from agents.dq_agent import DQAgent
from parsers.api_parser import APIParser
from parsers.excel_parser import ExcelParser

router = APIRouter()

_jobs: dict[str, dict] = {}

_JOB_TTL = 60  # seconds before a completed/failed job is removed


def _extract_id(prompt: str) -> Optional[str]:
    for pattern in [
        r"report\s+id\s*[-:]\s*([A-Za-z0-9_-]+)",
        r"report\s+([A-Za-z0-9_-]+)",
        r"\bid\s*[-:]\s*([A-Za-z0-9_-]+)",
        r"\b([A-Z0-9]{4,})\b",
    ]:
        m = re.search(pattern, prompt, re.IGNORECASE)
        if m:
            return m.group(1)
    return None


async def _cleanup_after(job_id: str) -> None:
    await asyncio.sleep(_JOB_TTL)
    _jobs.pop(job_id, None)
    logger.info(f"[cleanup] Removed job {job_id}")


async def _run(job_id: str, data: bytes, filename: str = "data.xlsx"):
    try:
        _jobs[job_id].update({"status": "running", "progress": 10, "message": "Parsing data..."})
        df = ExcelParser().parse_bytes(data, filename)
        _jobs[job_id].update({"progress": 25, "message": "Running DQ agent..."})
        result = await DQAgent().run(
            df,
            job_id=job_id,
            progress_callback=_jobs[job_id],
            source_bytes=data,
            source_filename=filename,
        )
        _jobs[job_id].update({"status": "completed", "progress": 100,
                               "message": "Analysis complete", "result": result})
    except Exception as e:
        logger.error(f"Job {job_id} failed: {e}")
        _jobs[job_id].update({"status": "failed", "message": str(e)})
    finally:
        asyncio.create_task(_cleanup_after(job_id))


@router.post("/report-id")
async def analyze_report(req: AnalyzeReportRequest, bg: BackgroundTasks):
    report_id = req.report_id or _extract_id(req.prompt)
    if not report_id:
        raise HTTPException(400, "Cannot extract report ID from prompt.")
    try:
        excel_bytes = await APIParser().fetch_report(report_id)
    except Exception as e:
        raise HTTPException(502, f"Failed to fetch report: {e}")
    jid = str(uuid.uuid4())
    _jobs[jid] = {"job_id": jid, "status": "pending", "progress": 0,
                  "source": f"report:{report_id}", "message": "Queued"}
    bg.add_task(_run, jid, excel_bytes)
    return {"job_id": jid, "report_id": report_id, "status": "pending"}


@router.post("/upload")
async def analyze_upload(bg: BackgroundTasks, file: UploadFile = File(...)):
    if not file.filename.lower().endswith((".xlsx", ".xls", ".csv")):
        raise HTTPException(400, "Only .xlsx / .xls / .csv files accepted.")
    contents = await file.read()
    jid = str(uuid.uuid4())
    _jobs[jid] = {"job_id": jid, "status": "pending", "progress": 0,
                  "source": f"upload:{file.filename}", "message": "Queued"}
    bg.add_task(_run, jid, contents, file.filename)
    return {"job_id": jid, "filename": file.filename, "status": "pending"}


@router.get("/jobs/{job_id}")
async def job_status(job_id: str):
    job = _jobs.get(job_id)
    if not job:
        raise HTTPException(404, f"Job {job_id} not found.")
    return job


@router.get("/jobs")
async def list_jobs():
    return list(_jobs.values())[-50:]