import sys
from pathlib import Path

import polars as pl

# Add analytics folder to Python path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.event_processing import (
    process_activity_events,
    calculate_context_switching_metrics,
)


def validate_metrics(metrics: pl.DataFrame, processed: pl.DataFrame):
    """Validate analytical metric calculations."""

    required_columns = [
        "developer_id",
        "total_events",
        "context_switch_count",
        "interruption_count",
        "context_switches_per_hour",
        "context_switch_tax_sec",
        "context_switch_tax_min",
        "context_switch_tax_percent",
    ]

    # Check required columns
    missing = [
        col for col in required_columns
        if col not in metrics.columns
    ]
    assert not missing, f"Missing columns: {missing}"

    # Check event totals
    assert metrics["total_events"].sum() == processed.height, (
        "Total event count does not match processed data"
    )

    # Check metric values
    assert (metrics["total_events"] >= 0).all()
    assert (metrics["context_switch_count"] >= 0).all()
    assert (metrics["interruption_count"] >= 0).all()
    assert (metrics["context_switches_per_hour"] >= 0).all()

    # Validate context-switch duration conversion
    expected_minutes = metrics["context_switch_tax_sec"] / 60

    assert (
        (metrics["context_switch_tax_min"] - expected_minutes).abs()
        < 0.001
    ).all(), "Context switch seconds/minutes mismatch"

    # Validate percentage range
    assert (
        metrics["context_switch_tax_percent"]
        .is_between(0, 100)
    ).all(), "Invalid context switch percentage"

    print("All analytical metric validations passed!")
    print(f"Processed events: {processed.height}")
    print(f"Developers analyzed: {metrics.height}")
    print(metrics)


if __name__ == "__main__":
    df = pl.read_csv("analytics/sample/activity_events.csv")

    processed = process_activity_events(df)

    metrics = calculate_context_switching_metrics(processed)

    validate_metrics(metrics, processed)

# Validate interruption rate
    expected_rate = (
        metrics["interruption_count"]
        / metrics["total_events"]
        * 100
    )

    assert (
        (metrics["interruption_rate_percent"] - expected_rate).abs()
        < 0.001
    ).all(), "Interruption rate mismatch"

    # Validate context-switch recovery tax
    expected_tax = metrics["context_switch_count"] * 300

    assert (
        metrics["context_switch_tax_sec"] == expected_tax
    ).all(), "Context switch tax mismatch"

    print("Interruption rate validation passed!")
    print("Recovery tax validation passed!")