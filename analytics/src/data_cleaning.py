import polars as pl


def clean_activity_data(df: pl.DataFrame) -> pl.DataFrame:
    """Clean and validate developer activity events."""

    # Remove duplicate events
    df = df.unique(subset=["event_id"], keep="last")

    # Remove records with missing required values
    df = df.filter(
        pl.col("event_id").is_not_null()
        & pl.col("developer_id").is_not_null()
        & pl.col("timestamp").is_not_null()
        & pl.col("duration_sec").is_not_null()
    )

    # Remove invalid durations
    df = df.filter(pl.col("duration_sec") > 0)

    # Clean text fields
    df = df.with_columns(
        pl.col("developer_name").str.strip_chars(),
        pl.col("source").str.strip_chars(),
        pl.col("event_type").str.strip_chars(),
        pl.col("category").str.strip_chars(),
    )

    return df