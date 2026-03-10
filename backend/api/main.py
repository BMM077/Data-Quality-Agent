"""LogiDQ — FastAPI Application"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger
import uvicorn

from core.config import settings
from api.routes.analyze import router as analyze_router
from api.routes.rules import router as rules_router
from vector_db.chroma_client import ChromaClient
from rules_engine.engine import RuleEngine

app = FastAPI(
    title="LogiDQ — Agentic Data Quality Platform",
    description="Enterprise agentic data quality for logistics & supply chain",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_list() + ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(analyze_router, prefix="/api/analyze", tags=["Analysis"])
app.include_router(rules_router, prefix="/api/rules", tags=["Rules"])


@app.on_event("startup")
async def startup():
    logger.info("🚢 LogiDQ starting up...")
    chroma = ChromaClient()
    await chroma.initialize()
    engine = RuleEngine()
    await engine.initialize()
    logger.info("🟢 LogiDQ ready")


@app.get("/api/health")
async def health():
    return {"status": "healthy", "service": "LogiDQ", "version": "1.0.0"}


if __name__ == "__main__":
    uvicorn.run("api.main:app", host="0.0.0.0", port=8000, reload=True)
