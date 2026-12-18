import polars as pl

from src.clickhouse_connection import get_clickhouse_client
from src.data_cleaning import clean_activity_data


def ingest_activity_data():
    # Read sample CSV
    df = pl.read_csv("sample/activity_events.csv")

    # Parse timestamp and boolean columns
    df = df.with_columns(
        pl.col("timestamp").str.to_datetime(
            format="%Y-%m-%d %H:%M:%S"
        ),
        pl.col("is_interruption").cast(pl.Boolean),
        pl.col("duration_sec").cast(pl.UInt32),
    )

    # Clean the data
    df = clean_activity_data(df)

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

    # Insert into ClickHouse
    client = get_clickhouse_client()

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

    print(f"Successfully inserted {len(rows)} records!")


if __name__ == "__main__":
    ingest_activity_data()