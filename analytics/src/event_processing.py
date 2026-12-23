import polars as pl


def process_activity_events(df: pl.DataFrame) -> pl.DataFrame:
    """Classify developer events and process timestamps."""

    # Normalize text fields
    df = df.with_columns(
        pl.col("event_type")
        .cast(pl.String)
        .str.strip_chars()
        .str.to_lowercase(),

        pl.col("category")
        .cast(pl.String)
        .str.strip_chars()
        .str.to_lowercase(),
    )

    # Convert interruption flag to Boolean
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

    # Calculate session duration
    df = df.with_columns(
        (
            pl.col("session_end") - pl.col("session_start")
        ).dt.total_seconds().alias("session_duration_sec"),

        pl.col("is_coding").alias("is_uninterrupted"),
    )

    return df.drop([
        "previous_timestamp",
        "previous_is_coding",
        "session_start_flag",
        "session_number",
    ])


def calculate_context_switching_metrics(
    df: pl.DataFrame,
) -> pl.DataFrame:
    """Calculate context switching frequency, interruptions and tax."""

    df = df.sort(["developer_id", "timestamp"])

    # Identify previous category for each developer
    df = df.with_columns(
        pl.col("category")
        .shift(1)
        .over("developer_id")
        .alias("previous_category")
    )

    # Identify context switches
    df = df.with_columns(
        (
            pl.col("category") != pl.col("previous_category")
        )
        .fill_null(False)
        .alias("is_context_switch")
    )

    # Calculate developer-level metrics
    metrics = df.group_by("developer_id").agg(
        pl.len().alias("total_events"),

        pl.col("is_context_switch")
        .sum()
        .alias("context_switch_count"),

        pl.col("is_interruption")
        .fill_null(False)
        .sum()
        .alias("interruption_count"),

        pl.col("timestamp").min().alias("first_event"),

        pl.col("timestamp").max().alias("last_event"),
    )

    # Calculate tracking duration and interruption rate
    metrics = metrics.with_columns(
        (
            pl.col("last_event") - pl.col("first_event")
        ).dt.total_seconds().alias("tracking_duration_sec"),

        (
            pl.col("interruption_count")
            / pl.col("total_events")
            * 100
        ).alias("interruption_rate_percent"),
    )

    # Calculate context switches per hour
    metrics = metrics.with_columns(
        pl.when(pl.col("tracking_duration_sec") > 0)
        .then(
            pl.col("context_switch_count")
            / (pl.col("tracking_duration_sec") / 3600)
        )
        .otherwise(0.0)
        .alias("context_switches_per_hour")
    )

    # Initial context switching tax assumption: 5 minutes per switch
    recovery_time_sec = 300

    metrics = metrics.with_columns(
        (
            pl.col("context_switch_count") * recovery_time_sec
        ).alias("context_switch_tax_sec")
    )

    # Convert estimated tax into minutes
    metrics = metrics.with_columns(
        (
            pl.col("context_switch_tax_sec") / 60
        ).alias("context_switch_tax_min")
    )

    # Calculate context switching tax percentage
    metrics = metrics.with_columns(
        pl.when(pl.col("tracking_duration_sec") > 0)
        .then(
            pl.col("context_switch_tax_sec")
            / pl.col("tracking_duration_sec")
            * 100
        )
        .otherwise(0.0)
        .alias("context_switch_tax_percent")
    )

    return metrics.drop([
        "first_event",
        "last_event",
        "tracking_duration_sec",
    ])
      