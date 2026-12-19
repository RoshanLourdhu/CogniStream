import polars as pl


def clean_activity_data(df: pl.DataFrame) -> pl.DataFrame:
    """Clean and validate developer activity events."""

    # Clean text fields
    text_columns = [
        "event_id",
        "developer_id",
        "developer_name",
        "source",
        "event_type",
        "category",
    ]

    existing_columns = [
        col for col in text_columns
        if col in df.columns and df.schema[col] == pl.String
    ]

    df = df.with_columns(
        pl.col(col).str.strip_chars()
        for col in existing_columns
    )

    # Convert duration to numeric
    df = df.with_columns(
        pl.col("duration_sec").cast(pl.Float64, strict=False)
    )

    # Validate timestamp
    if df.schema["timestamp"] == pl.String:
        df = df.with_columns(
            pl.col("timestamp").str.to_datetime(strict=False)
        )

    # Remove missing and empty required values
    df = df.filter(
        pl.col("event_id").is_not_null()
        & (pl.col("event_id").cast(pl.String).str.strip_chars() != "")
        & pl.col("developer_id").is_not_null()
        & (pl.col("developer_id").cast(pl.String).str.strip_chars() != "")
        & pl.col("timestamp").is_not_null()
        & pl.col("duration_sec").is_not_null()
        & (pl.col("duration_sec") > 0)
    )

    # Remove duplicate events after validation
    df = df.unique(subset=["event_id"], keep="last")

    return df