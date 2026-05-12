import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from datetime import datetime
from models import PipelineEvent, PipelineStatus
from storage import storage
from triage import triage_service


# ── Lifespan ────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    await storage.connect()
    print("CI/CD Observer ready")
    yield
    print("Shutting down")

app = FastAPI(
    title       = "CI/CD Observability Service",
    description = "LLM-powered pipeline failure triage",
    lifespan    = lifespan
)


# ── Request model ────────────────────────────────────────────
class PipelineEventRequest(BaseModel):
    pipeline_id:  str
    repo_name:    str
    branch:       str
    stage:        str
    status:       str
    logs:         str
    triggered_by: str
    timestamp:    str = None


# ── Endpoints ────────────────────────────────────────────────

@app.post("/pipeline/event")
async def receive_event(request: PipelineEventRequest):
    """
    Main endpoint — CI/CD system posts every pipeline event here.
    If it's a failure, we triage it immediately with Gemini.
    """

    # Build the event
    event = PipelineEvent(
        pipeline_id  = request.pipeline_id,
        repo_name    = request.repo_name,
        branch       = request.branch,
        stage        = request.stage,
        status       = PipelineStatus(request.status),
        logs         = request.logs,
        triggered_by = request.triggered_by,
        timestamp    = datetime.fromisoformat(request.timestamp)
                       if request.timestamp else datetime.now()
    )

    # Always save the event
    await storage.save_event(event)

    # Only triage failures — not started/passed/cancelled
    if event.status != PipelineStatus.FAILED:
        return {
            "pipeline_id": event.pipeline_id,
            "status":      event.status,
            "triaged":     False,
            "message":     "Event recorded, no triage needed"
        }

    # Run triage — this is the LLM call
    result = triage_service.triage(
        pipeline_id  = event.pipeline_id,
        repo_name    = event.repo_name,
        branch       = event.branch,
        stage        = event.stage.value,
        triggered_by = event.triggered_by,
        logs         = event.logs
    )

    # Save the triage result
    await storage.save_triage(result)

    return {
        "pipeline_id":   result.pipeline_id,
        "status":        "failed",
        "triaged":       True,
        "category":      result.category.value,
        "severity":      result.severity.value,
        "root_cause":    result.root_cause,
        "suggested_fix": result.suggested_fix,
        "confidence":    result.confidence,
        "triage_time_ms": result.triage_time_ms
    }


@app.get("/dashboard")
async def dashboard():
    """Recent failures with their triage results"""
    failures = await storage.get_recent_failures(limit=20)
    return {
        "total":    len(failures),
        "failures": failures
    }


@app.get("/stats")
async def stats():
    """
    Aggregate stats — this is where you prove the resume claim.
    avg_triage_ms should be under 200ms (or 300ms in mock mode).
    """
    return await storage.get_stats()


@app.get("/health")
async def health():
    return {
        "status":    "ok",
        "timestamp": datetime.now().isoformat()
    }