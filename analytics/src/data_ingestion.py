import polars as pl

from src.clickhouse_connection import get_clickhouse_client
from src.data_cleaning import clean_activity_data


def ingest_activity_data():
    # Read sample CSV
    df = pl.read_csv("sample/activity_events.csv")

    # Parse timestamp and boolean columns
    df = df.with_columns(
        pl.col("timestamp").str.to_datetime(
            format="%Y-%m-%d %H:%M:%S",
            strict=False
        ),
        pl.col("is_interruption").cast(
            pl.Boolean, strict=False
        ),
    )

    # Clean the data
    df = clean_activity_data(df)

    client = get_clickhouse_client()

    # Fetch existing event IDs
    existing_ids = client.query(
        "SELECT event_id FROM activity_events"
    ).result_rows

    existing_ids = {str(row[0]) for row in existing_ids}

    # Keep only new events
    df = df.filter(
        ~pl.col("event_id").cast(pl.String).is_in(
            list(existing_ids)
        )
    )

    if df.is_empty():
        print("No new records to insert. All events already exist.")
        return

    # Convert to rows
    rows = df.select([
        "event_id",
        "developer_id",
        "developer_name",
        "timestamp",
        "duration_sec",
        "source",
        "event_type",
        "category",
        "is_interruption",
        "context_tag",
        "metadata",
    ]).rows()

    # Insert new records
    client.insert(
        "activity_events",
        rows,
        column_names=[
            "event_id",
            "developer_id",
            "developer_name",
            "timestamp",
            "duration_sec",
            "source",
            "event_type",
            "category",
            "is_interruption",
            "context_tag",
            "metadata",
        ],
    )

    print(f"Successfully inserted {len(rows)} new records!")


if __name__ == "__main__":
    ingest_activity_data()