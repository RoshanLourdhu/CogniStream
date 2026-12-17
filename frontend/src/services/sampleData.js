export const SAMPLE_REFERENCE_DATE = '2026-12-15';

export const SOURCE_RECOVERY_MINUTES = {
  GitHub: 16,
  Slack: 14,
  Jira: 12,
  'VS Code': 9,
};

/**
 * Generate a deterministic 90-day sample dataset for frontend preview when
 * analytics endpoints are not yet exposed by FastAPI.
 * @param {number} days
 */
function buildSampleDailyDataset(days = 90) {
  const end = new Date(`${SAMPLE_REFERENCE_DATE}T00:00:00Z`);
  const records = [];

  for (let offset = days - 1; offset >= 0; offset -= 1) {
    const current = new Date(end.getTime() - offset * 86400000);
    const isoDate = current.toISOString().slice(0, 10);
    const dayOfWeek = current.getUTCDay();
    const isWeekend = dayOfWeek === 0 || dayOfWeek === 6;
    const wave = Math.sin((days - offset) * 0.45);
    const secondary = Math.cos((days - offset) * 0.25);

    const focusHours = Number(
      (isWeekend ? 1.8 + 0.5 * wave : 4.2 + 0.9 * wave + 0.3 * secondary).toFixed(1),
    );
    const avgFlowDurationMin = Math.round(
      isWeekend ? 48 + 8 * wave : 74 + 14 * wave + 5 * secondary,
    );
    const cognitiveLoad = Math.round(
      isWeekend ? 26 + 6 * secondary : 48 - 10 * wave + 7 * secondary,
    );

    const slackCount = isWeekend ? 1 : Math.max(2, Math.round(6 + 2.5 * secondary));
    const githubCount = isWeekend ? 1 : Math.max(1, Math.round(4 + 1.8 * wave));
    const jiraCount = isWeekend ? 0 : Math.max(1, Math.round(3 + 1.4 * secondary));
    const vscodeCount = isWeekend ? 1 : Math.max(1, Math.round(2 + 1.1 * wave));

    const totalInterruptions =
      slackCount + githubCount + jiraCount + vscodeCount;
    const contextSwitches = Math.max(
      2,
      Math.round(totalInterruptions * 1.35 + (isWeekend ? 0 : 2)),
    );

    records.push({
      date: isoDate,
      focusHours,
      avgFlowDurationMin,
      cognitiveLoad: Math.max(18, Math.min(85, cognitiveLoad)),
      contextSwitches,
      interruptionsBySource: {
        GitHub: githubCount,
        Slack: slackCount,
        Jira: jiraCount,
        'VS Code': vscodeCount,
      },
    });
  }

  return records;
}

export const SAMPLE_DAILY_DATASET = buildSampleDailyDataset(90);

export const SAMPLE_SESSIONS = [
  {
    id: 'FS-208',
    date: '2026-12-15',
    workspace: 'cognistream-frontend',
    source: 'VS Code · GitHub',
    durationMinutes: 118,
    switches: 2,
    cognitiveLoad: 36,
  },
  {
    id: 'FS-207',
    date: '2026-12-14',
    workspace: 'api-ingestion-pipeline',
    source: 'VS Code · GitHub',
    durationMinutes: 94,
    switches: 4,
    cognitiveLoad: 52,
  },
  {
    id: 'FS-206',
    date: '2026-12-12',
    workspace: 'activity-validation-rules',
    source: 'VS Code · Jira',
    durationMinutes: 76,
    switches: 6,
    cognitiveLoad: 68,
  },
  {
    id: 'FS-205',
    date: '2026-12-10',
    workspace: 'dashboard-charts',
    source: 'VS Code · Slack',
    durationMinutes: 105,
    switches: 3,
    cognitiveLoad: 41,
  },
  {
    id: 'FS-198',
    date: '2026-11-29',
    workspace: 'airflow-dag-prototype',
    source: 'VS Code · GitHub',
    durationMinutes: 88,
    switches: 5,
    cognitiveLoad: 59,
  },
  {
    id: 'FS-184',
    date: '2026-11-20',
    workspace: 'clickhouse-schema-draft',
    source: 'VS Code · Jira',
    durationMinutes: 64,
    switches: 7,
    cognitiveLoad: 74,
  },
  {
    id: 'FS-142',
    date: '2026-10-18',
    workspace: 'telemetry-event-model',
    source: 'VS Code · GitHub',
    durationMinutes: 125,
    switches: 2,
    cognitiveLoad: 34,
  },
  {
    id: 'FS-119',
    date: '2026-09-28',
    workspace: 'cognistream-bootstrap',
    source: 'VS Code',
    durationMinutes: 110,
    switches: 3,
    cognitiveLoad: 39,
  },
];
