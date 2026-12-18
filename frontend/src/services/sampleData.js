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

    const slackInterruptions = isWeekend ? 1 : Math.max(2, Math.round(6 + 2.5 * secondary));
    const githubInterruptions = isWeekend ? 1 : Math.max(1, Math.round(4 + 1.8 * wave));
    const jiraInterruptions = isWeekend ? 0 : Math.max(1, Math.round(3 + 1.4 * secondary));
    const vscodeInterruptions = isWeekend ? 1 : Math.max(1, Math.round(2 + 1.1 * wave));

    const totalInterruptions =
      slackInterruptions + githubInterruptions + jiraInterruptions + vscodeInterruptions;
    const contextSwitches = Math.max(
      2,
      Math.round(totalInterruptions * 1.35 + (isWeekend ? 0 : 2)),
    );

    // Per-tool developer activity metrics (sample data)
    const commits = isWeekend ? 1 : Math.max(2, Math.round(5 + 2.4 * wave));
    const pullRequests = isWeekend ? 0 : Math.max(1, Math.round(2 + 1.2 * secondary));
    const activeRepos = isWeekend ? 1 : Math.max(1, Math.round(2 + Math.abs(wave)));

    const slackMessages = isWeekend ? 4 : Math.max(8, Math.round(24 + 9 * secondary));
    const slackThreads = isWeekend ? 1 : Math.max(2, Math.round(7 + 3 * wave));

    const jiraCreated = isWeekend ? 0 : Math.max(0, Math.round(1.5 + 1.1 * wave));
    const jiraCompleted = isWeekend ? 0 : Math.max(1, Math.round(2 + 1.3 * secondary));
    const jiraUpdated = isWeekend ? 1 : Math.max(1, Math.round(4 + 1.8 * wave));

    const codingHours = Number((focusHours * 1.25).toFixed(1));
    const focusedCodingHours = focusHours;
    const vscodeSessions = isWeekend ? 1 : Math.max(2, Math.round(3 + 1.2 * secondary));

    records.push({
      date: isoDate,
      focusHours,
      avgFlowDurationMin,
      cognitiveLoad: Math.max(18, Math.min(85, cognitiveLoad)),
      contextSwitches,
      interruptionsBySource: {
        GitHub: githubInterruptions,
        Slack: slackInterruptions,
        Jira: jiraInterruptions,
        'VS Code': vscodeInterruptions,
      },
      toolActivity: {
        github: {
          commits,
          pullRequests,
          activeRepos,
          totalEvents: commits + pullRequests,
        },
        slack: {
          messages: slackMessages,
          threads: slackThreads,
          interruptions: slackInterruptions,
          totalEvents: slackMessages + slackThreads,
        },
        jira: {
          created: jiraCreated,
          completed: jiraCompleted,
          updated: jiraUpdated,
          totalEvents: jiraCreated + jiraCompleted + jiraUpdated,
        },
        vscode: {
          codingHours,
          focusedCodingHours,
          sessions: vscodeSessions,
          totalEvents: vscodeSessions,
        },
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

export const SAMPLE_ACTIVITY_TIMELINE = [
  {
    id: 'ACT-508',
    date: '2026-12-15',
    time: '16:40',
    source: 'GitHub',
    category: 'Pull Request',
    description: 'Opened PR #142 for Developer Activity Analytics views in cognistream-frontend',
  },
  {
    id: 'ACT-507',
    date: '2026-12-15',
    time: '15:15',
    source: 'VS Code',
    category: 'Focused Coding',
    description: '1h 58m uninterrupted editing session in src/charts and src/pages',
  },
  {
    id: 'ACT-506',
    date: '2026-12-15',
    time: '13:50',
    source: 'Slack',
    category: 'Channel Thread',
    description: 'Discussed FastAPI telemetry schema alignment in #eng-cognistream',
  },
  {
    id: 'ACT-505',
    date: '2026-12-14',
    time: '17:20',
    source: 'Jira',
    category: 'Issue Completed',
    description: 'Moved CS-118 "Interactive date filters & error states" to Done',
  },
  {
    id: 'ACT-504',
    date: '2026-12-13',
    time: '11:30',
    source: 'GitHub',
    category: 'Commit Push',
    description: 'Pushed 3 commits to branch navya refining Tremor chart tooltips',
  },
  {
    id: 'ACT-503',
    date: '2026-12-10',
    time: '14:05',
    source: 'Slack',
    category: 'Interruption',
    description: 'Notification burst from #alerts-ci during dashboard refactoring',
  },
  {
    id: 'ACT-502',
    date: '2026-11-29',
    time: '10:45',
    source: 'Jira',
    category: 'Issue Updated',
    description: 'Updated acceptance criteria on CS-94 "Airflow ingestion DAG"',
  },
  {
    id: 'ACT-501',
    date: '2026-10-18',
    time: '09:30',
    source: 'VS Code',
    category: 'Focused Coding',
    description: '2h 05m deep-work session on telemetry event model',
  },
];

export const SAMPLE_INTEGRATION_DEFINITIONS = [
  {
    id: 'github',
    name: 'GitHub',
    description: 'Commits, pull requests, and repository activity',
    status: 'sample',
  },
  {
    id: 'slack',
    name: 'Slack',
    description: 'Channel messages, threads, and notification interruptions',
    status: 'sample',
  },
  {
    id: 'jira',
    name: 'Jira',
    description: 'Issues created, updated, and completed',
    status: 'unavailable',
  },
  {
    id: 'vscode',
    name: 'VS Code ActivityWatch',
    description: 'Editor sessions and focused coding durations',
    status: 'disconnected',
  },
];
