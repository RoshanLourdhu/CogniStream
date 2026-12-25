"""Opt-in live integration tests for ClickHouseActivityRepository.

Executed only when RUN_CLICKHOUSE_INTEGRATION_TESTS=true is set in the
environment and a ClickHouse server initialized with cognistream.activity_events
is reachable.
"""

from datetime import datetime, timedelta, timezone
import os
import uuid

import pytest

from app.core.config import Settings
from app.core.event_classification import classify_event_type
from app.core.exceptions import DuplicateActivityError
from app.db.clickhouse import ClickHouseConnectionManager
from app.models.activity import ActivitySource, DeveloperActivityEvent
from app.repositories.activity_repository import ClickHouseActivityRepository

RUN_LIVE_TESTS = os.getenv("RUN_CLICKHOUSE_INTEGRATION_TESTS", "false").lower() == "true"

pytestmark = pytest.mark.skipif(
    not RUN_LIVE_TESTS,
    reason="Live ClickHouse integration tests are opt-in (set RUN_CLICKHOUSE_INTEGRATION_TESTS=true).",
)


@pytest.fixture
def live_clickhouse_repo():
    """Provide a connected ClickHouseActivityRepository with isolated test cleanup."""
    test_dev_id = f"test-dev-{uuid.uuid4().hex[:10]}"
    settings = Settings(
        clickhouse_enabled=True,
        clickhouse_host=os.getenv("CLICKHOUSE_HOST", "localhost"),
        clickhouse_port=int(os.getenv("CLICKHOUSE_PORT", "8123")),
        clickhouse_database=os.getenv("CLICKHOUSE_DATABASE", "cognistream"),
        clickhouse_table=os.getenv("CLICKHOUSE_TABLE", "activity_events"),
        clickhouse_user=os.getenv("CLICKHOUSE_USER", "default"),
        clickhouse_password=os.getenv("CLICKHOUSE_PASSWORD", ""),
    )
    manager = ClickHouseConnectionManager(settings)
    client = manager.connect()
    repo = ClickHouseActivityRepository(manager)

    try:
        yield repo, client, manager.qualified_table, test_dev_id
    finally:
        if client is not None:
            client.command(
                f"ALTER TABLE {manager.qualified_table} DELETE WHERE developer_id = %(dev_id)s "
                "SETTINGS mutations_sync = 1",
                parameters={"dev_id": test_dev_id},
            )
        manager.close()


def test_live_clickhouse_connectivity_and_table_availability(live_clickhouse_repo) -> None:
    """ClickHouse server should be reachable and cognistream.activity_events should exist."""
    _repo, client, qualified_table, test_dev_id = live_clickhouse_repo
    assert client.ping() is True
    result = client.query(f"EXISTS TABLE {qualified_table}")
    assert result.result_rows[0][0] == 1
    assert _repo.list_events(developer_id=test_dev_id) == []


def test_live_clickhouse_crud_filters_uuid_and_canonical_metadata(
    live_clickhouse_repo,
) -> None:
    """Verify single/batch insert, duplicates, filtering, ordering, and metadata round-trip."""
    repo, _client, _table, test_dev_id = live_clickhouse_repo
    base_ts = datetime(2026, 12, 25, 9, 0, 0, tzinfo=timezone.utc)

    single = DeveloperActivityEvent(
        event_id=f"custom-non-uuid-{uuid.uuid4().hex[:8]}",
        developer_id=test_dev_id,
        source=ActivitySource.VSCODE,
        event_type="active_coding",
        timestamp=base_ts,
        application="VS Code",
        activity_details={
            "developer_name": "Test Dev",
            "duration_sec": 600,
            "category": "deep_work",
            "is_interruption": False,
            "raw_source": "vscode_activitywatch",
            "canonical_event_type": classify_event_type("active_coding").value,
        },
    )

    repo.insert_event(single)
    with pytest.raises(DuplicateActivityError):
        repo.insert_event(single)

    batch_events = [
        DeveloperActivityEvent(
            event_id=str(uuid.uuid4()),
            developer_id=test_dev_id,
            source=ActivitySource.SLACK,
            event_type="slack_message_thread",
            timestamp=base_ts + timedelta(minutes=10),
            application="Slack",
            activity_details={
                "duration_sec": 120,
                "is_interruption": True,
                "canonical_event_type": classify_event_type("slack_message_thread").value,
            },
        ),
        DeveloperActivityEvent(
            event_id=str(uuid.uuid4()),
            developer_id=test_dev_id,
            source=ActivitySource.GITHUB,
            event_type="pr_review",
            timestamp=base_ts + timedelta(minutes=20),
            application="GitHub",
            activity_details={
                "duration_sec": 300,
                "is_interruption": True,
                "canonical_event_type": classify_event_type("pr_review").value,
            },
        ),
    ]

    inserted = repo.insert_batch(batch_events + [single])
    assert len(inserted) == 2

    all_dev = repo.list_events(developer_id=test_dev_id)
    assert len(all_dev) == 3
    # Descending timestamp order
    assert all_dev[0].event_type == "pr_review"
    assert all_dev[-1].event_id == single.event_id
    assert all_dev[-1].activity_details["raw_source"] == "vscode_activitywatch"
    assert all_dev[-1].activity_details["canonical_event_type"] == "coding"

    slack_only = repo.list_events(developer_id=test_dev_id, source=ActivitySource.SLACK)
    assert len(slack_only) == 1
    assert slack_only[0].activity_details["is_interruption"] is True

    date_filtered = repo.list_events(
        developer_id=test_dev_id,
        start_date=base_ts + timedelta(minutes=15),
    )
    assert len(date_filtered) == 1
    assert date_filtered[0].event_type == "pr_review"
