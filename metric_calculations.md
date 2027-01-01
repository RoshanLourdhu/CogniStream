# CogniStream – Analytical Metric Calculations

## 1. Overview

This document explains the analytical metrics calculated
for developer activity events.

Metrics are calculated separately for each developer using
Polars DataFrames.

## 2. Event Ordering

Before calculating metrics, events are sorted by:

- developer_id
- timestamp

The previous event category is identified using a
grouped shift operation.

## 3. Metric Definitions

### Total Events
Counts the total number of activity events per developer.

Formula:
Total Events = Count of Events

### Context Switch Count
Counts category changes between consecutive events
belonging to the same developer.

Formula:
Context Switch Count =
Number of Current Category != Previous Category

The first event for each developer is not counted.

### Interruption Count
Counts events where is_interruption is True.

### Interruption Rate

Formula:
Interruption Rate (%) =
(Interruption Count / Total Events) * 100

### Tracking Duration

Formula:
Tracking Duration (seconds) =
Last Event Timestamp - First Event Timestamp

### Context Switches Per Hour

Formula:
Context Switches Per Hour =
Context Switch Count / Tracking Duration (hours)

If tracking duration is zero, the result is zero.

### Context Switching Tax (Seconds)

An initial estimated recovery-time assumption of
300 seconds (5 minutes) per context switch is used.

Formula:
Context Switching Tax (seconds) =
Context Switch Count * 300

### Context Switching Tax (Minutes)

Formula:
Context Switching Tax (minutes) =
Context Switching Tax (seconds) / 60

### Context Switching Tax Percentage

Formula:
Context Switching Tax (%) =
(Context Switching Tax (seconds) /
Tracking Duration (seconds)) * 100

If tracking duration is zero, the result is zero.

## 4. Sample Analytical Results

For the sample dataset:

| Metric | DEV001 | DEV002 |
|---|---:|---:|
| Total Events | 3 | 1 |
| Context Switches | 2 | 0 |
| Interruptions | 1 | 0 |
| Tracking Duration | 35 min | 0 min |
| Switches Per Hour | 3.4286 | 0 |
| Tax (Seconds) | 600 | 0 |
| Tax (Minutes) | 10 | 0 |
| Tax Percentage | 28.57% | 0% |

## 5. Assumptions and Limitations

- Context switches are identified through category changes.
- The first event for each developer is excluded from
  context-switch counting.
- Five minutes of recovery time per switch is an initial
  analytical assumption, not a measured value.
- Context switching tax is an estimated indicator.
- Actual cognitive recovery time may vary by developer
  and activity.
- A single event has zero tracking duration.

- Jira ticket changes stored in metadata.context_switched
  represent ticket-level changes and are separate from
  analytical category-based context switches.

## 6. Validation

Analytical validation checks:

- Required metric columns exist.
- Total event counts match processed events.
- Counts are non-negative.
- Context-switch tax seconds and minutes are consistent.
- Context-switch tax percentage is between 0 and 100.

Validation result:
All analytical metric validations passed.