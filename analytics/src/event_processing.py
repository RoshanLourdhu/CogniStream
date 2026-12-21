import polars as pl


def process_activity_events(df: pl.DataFrame) -> pl.DataFrame:
    """Classify developer events and process timestamps."""

    # Normalize event text fields
    df = df.with_columns(
        pl.col("event_type").cast(pl.String).str.strip_chars().str.to_lowercase(),
        pl.col("category").cast(pl.String).str.strip_chars().str.to_lowercase(),
    )

    # Convert interruption flag
    if df.schema["is_interruption"] == pl.String:
        df = df.with_columns(
            pl.col("is_interruption")
            .str.to_lowercase()
            .is_in(["true", "1", "yes"])
            .alias("is_interruption")
        )

    # Process timestamps
    if df.schema["timestamp"] == pl.String:
        df = df.with_columns(
            pl.col("timestamp").str.to_datetime(
                format="%Y-%m-%d %H:%M:%S",
                strict=False,
            )
        )

    # Classify events
    df = df.with_columns(
        pl.when(pl.col("is_interruption").fill_null(False))
        .then(pl.lit("interruption"))
        .when(pl.col("event_type") == "coding")
        .then(pl.lit("focus"))
        .when(pl.col("event_type") == "message")
        .then(pl.lit("communication"))
        .otherwise(pl.lit("other"))
        .alias("event_class")
    )

    # Extract timestamp features
    df = df.with_columns(
        pl.col("timestamp").dt.date().alias("event_date"),
        pl.col("timestamp").dt.hour().alias("event_hour"),
        pl.col("timestamp").dt.strftime("%A").alias("day_of_week"),
        (pl.col("timestamp").dt.weekday() > 5).alias("is_weekend"),
    )

    # Classify time of day
    df = df.with_columns(
        pl.when(pl.col("event_hour").is_between(5, 11))
        .then(pl.lit("morning"))
        .when(pl.col("event_hour").is_between(12, 16))
        .then(pl.lit("afternoon"))
        .when(pl.col("event_hour").is_between(17, 20))
        .then(pl.lit("evening"))
        .otherwise(pl.lit("night"))
        .alias("time_period")
    )

    return df


def identify_coding_sessions(df: pl.DataFrame) -> pl.DataFrame:
    """Identify uninterrupted coding sessions for each developer."""

    df = df.sort(["developer_id", "timestamp"])

    # Identify coding events without interruptions
    df = df.with_columns(
        (
            (pl.col("event_type") == "coding")
            & (~pl.col("is_interruption").fill_null(False))
        ).alias("is_coding")
    )

    # Get previous event information
    df = df.with_columns(
        pl.col("timestamp")
        .shift(1)
        .over("developer_id")
        .alias("previous_timestamp"),

        pl.col("is_coding")
        .shift(1)
        .over("developer_id")
        .alias("previous_is_coding"),
    )

    # Start a new session after interruption or gap over 5 minutes
    df = df.with_columns(
        (
            pl.col("is_coding")
            & (
                pl.col("previous_timestamp").is_null()
                | (~pl.col("previous_is_coding").fill_null(False))
                | (
                    (pl.col("timestamp") - pl.col("previous_timestamp"))
                    .dt.total_seconds() > 300
                )
            )
        ).alias("session_start_flag")
    )

    # Generate session numbers per developer
    df = df.with_columns(
        pl.col("session_start_flag")
        .cast(pl.Int64)
        .cum_sum()
        .over("developer_id")
        .alias("session_number")
    )

    # Generate session IDs
    df = df.with_columns(
        pl.when(pl.col("is_coding"))
        .then(
            pl.concat_str(
                [
                    pl.col("developer_id"),
                    pl.lit("_"),
                    pl.col("session_number").cast(pl.String),
                ]
            )
        )
        .otherwise(None)
        .alias("session_id")
    )

    # Calculate session start time
    df = df.with_columns(
        pl.when(pl.col("is_coding"))
        .then(pl.col("timestamp").min().over("session_id"))
        .otherwise(None)
        .alias("session_start")
    )

    # Calculate session end time
    df = df.with_columns(
        pl.when(pl.col("is_coding"))
        .then(
            (
                pl.col("timestamp")
                + pl.duration(
                    seconds=pl.col("duration_sec").cast(pl.Int64)
                )
            ).max().over("session_id")
        )
        .otherwise(None)
        .alias("session_end")
    )

    # Calculate session duration in seconds
    df = df.with_columns(
        (
            pl.col("session_end") - pl.col("session_start")
        ).dt.total_seconds().alias("session_duration_sec"),

        pl.col("is_coding").alias("is_uninterrupted"),
    )

    # Remove temporary columns
    return df.drop([
        "previous_timestamp",
        "previous_is_coding",
        "session_start_flag",
        "session_number",
    ])