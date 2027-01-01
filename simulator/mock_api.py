from fastapi import FastAPI, HTTPException, Query
from typing import Optional
from simulator.activity_simulator import (
    DEFAULT_SEED,
    DEFAULT_SEED_STRATEGY,
    VALID_SEED_STRATEGIES,
    build_dataset,
)
from simulator.schema import VALID_SOURCES

app = FastAPI(
    title="CogniStream Activity Mock API",
    description="Simulates developer activity endpoints for Airflow ingestion",
    version="1.0.0",
)

SOURCE_ALIASES = {
    "vscode": "vscode_activitywatch",
    "vscode_activitywatch": "vscode_activitywatch",
    "github": "github",
    "slack": "slack",
    "jira": "jira",
}


def resolve_source(raw_source: str) -> Optional[str]:
    normalized = SOURCE_ALIASES.get(raw_source.strip().lower())
    if normalized and normalized in VALID_SOURCES:
        return normalized
    return None


def resolve_seed_strategy(raw_strategy: str) -> Optional[str]:
    normalized = raw_strategy.strip().lower()
    if normalized in VALID_SEED_STRATEGIES:
        return normalized
    return None


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "cognistream-activity-simulator"}


@app.get("/events")
def get_all_events(
    days: int = Query(default=1, ge=1, le=30),
    seed: int = Query(default=DEFAULT_SEED),
    source: Optional[str] = Query(default=None),
    seed_strategy: str = Query(default=DEFAULT_SEED_STRATEGY),
):
    normalized_strategy = resolve_seed_strategy(seed_strategy)
    if not normalized_strategy:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid seed_strategy. Must be one of {list(VALID_SEED_STRATEGIES)}.",
        )
    events = build_dataset(days=days, seed=seed, seed_strategy=normalized_strategy)
    if source is not None:
        normalized = resolve_source(source)
        if not normalized:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid source. Must be one of {sorted(VALID_SOURCES)} (or alias 'vscode').",
            )
        events = [e for e in events if e["source"] == normalized]
    return {"count": len(events), "events": events}


@app.get("/events/{source_name}")
def get_events_by_source(
    source_name: str,
    days: int = Query(default=1, ge=1, le=30),
    seed: int = Query(default=DEFAULT_SEED),
    seed_strategy: str = Query(default=DEFAULT_SEED_STRATEGY),
):
    normalized = resolve_source(source_name)
    if not normalized:
        raise HTTPException(status_code=404, detail="Unknown source endpoint")
    normalized_strategy = resolve_seed_strategy(seed_strategy)
    if not normalized_strategy:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid seed_strategy. Must be one of {list(VALID_SEED_STRATEGIES)}.",
        )
    events = build_dataset(days=days, seed=seed, seed_strategy=normalized_strategy)
    filtered = [e for e in events if e["source"] == normalized]
    return {"source": normalized, "count": len(filtered), "events": filtered}
