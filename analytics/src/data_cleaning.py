import polars as pl


def clean_activity_data(df: pl.DataFrame) -> pl.DataFrame:
    """Clean and validate developer activity events."""

    if df.is_empty():
        return df

    # Validate required columns
    required_columns = [
        "event_id",
        "developer_id",
        "timestamp",
        "duration_sec",
    ]

    missing_columns = [
        col for col in required_columns
        if col not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {missing_columns}"
        )

    # Clean text columns
    text_columns = [
        "event_id",
        "developer_id",
        "developer_name",
        "source",
        "event_type",
        "category",
        "context_tag",
    ]

    existing_columns = [
        col for col in text_columns
        if col in df.columns and df.schema[col] == pl.String
    ]

    df = df.with_columns(
        pl.col(col).str.strip_chars().replace("", None)
        for col in existing_columns
    )

    # Convert duration to numeric
    df = df.with_columns(
        pl.col("duration_sec").cast(
            pl.Float64,
            strict=False
        )
    )

    # Validate timestamp
    if df.schema["timestamp"] == pl.String:
        df = df.with_columns(
            pl.col("timestamp")
            .str.strip_chars()
            .str.to_datetime(strict=False)
        )

    # Remove invalid and missing records
    df = df.filter(
        pl.col("event_id").is_not_null()
        & pl.col("developer_id").is_not_null()
        & pl.col("timestamp").is_not_null()
        & pl.col("duration_sec").is_not_null()
        & pl.col("duration_sec").is_finite()
        & (pl.col("duration_sec") > 0)
    )

    # Remove duplicate event IDs
    df = df.unique(
        subset=["event_id"],
        keep="last",
        maintain_order=True
    )

    return df