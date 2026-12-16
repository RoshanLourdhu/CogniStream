from fastapi import FastAPI, HTTPException, Query
from typing import Optional
from simulator.activity_simulator import generate_dataset
from simulator.schema import VALID_SOURCES

app = FastAPI(
    title="CogniStream Activity Mock API",
    description="Simulates developer activity endpoints for Airflow ingestion",
    version="1.0.0",
)

@app.get("/health")
def health_check():
    return {"status": "ok", "service": "cognistream-activity-simulator"}

@app.get("/events")
def get_all_events(
    days: int = Query(default=1, ge=1, le=30),
    seed: int = Query(default=42),
    source: Optional[str] = Query(default=None),
):
    events = generate_dataset(days=days, seed=seed, output_path="simulator/data/latest_api_batch.json")
    if source:
        if source not in VALID_SOURCES:
            raise HTTPException(status_code=400, detail=f"Invalid source. Must be one of {sorted(VALID_SOURCES)}")
        events = [e for e in events if e["source"] == source]
    return {"count": len(events), "events": events}

@app.get("/events/{source_name}")
def get_events_by_source(
    source_name: str,
    days: int = Query(default=1, ge=1, le=30),
    seed: int = Query(default=42),
):
    source_map = {
        "vscode": "vscode_activitywatch",
        "vscode_activitywatch": "vscode_activitywatch",
        "github": "github",
        "slack": "slack",
        "jira": "jira",
    }
    normalized = source_map.get(source_name.lower())
    if not normalized:
        raise HTTPException(status_code=404, detail="Unknown source endpoint")
    events = generate_dataset(days=days, seed=seed, output_path="simulator/data/latest_api_batch.json")
    filtered = [e for e in events if e["source"] == normalized]
    return {"source": normalized, "count": len(filtered), "events": filtered}
