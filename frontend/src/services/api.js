import {
  computeComparisonDelta,
  filterRecordsByDateRange,
  formatReadableDate,
  getDateRangeMeta,
  getPreviousWindowRecords,
} from '../utils/dateFilters';

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1';
const HEALTH_URL = API_BASE_URL.replace(/\/api\/v1\/?$/, '') + '/health';
const REFERENCE_DATE = '2026-12-15';

/**
 * Generate a deterministic 90-day sample dataset for frontend preview when
 * analytics endpoints are not yet available on the backend.
 */
function buildSampleDailyDataset(days = 90) {
  const end = new Date(`${REFERENCE_DATE}T00:00:00Z`);
  const records = [];

  for (let offset = days - 1; offset >= 0; offset -= 1) {
    const current = new Date(end.getTime() - offset * 86400000);
    const isoDate = current.toISOString().slice(0, 10);
    const dayOfWeek = current.getUTCDay(); // 0 = Sun, 6 = Sat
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

const SAMPLE_DAILY_DATASET = buildSampleDailyDataset(90);

const SAMPLE_SESSIONS = [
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

const SOURCE_RECOVERY_MINUTES = {
  GitHub: 16,
  Slack: 14,
  Jira: 12,
  'VS Code': 9,
};

function aggregateMetrics(records) {
  const daysCount = records.length || 1;
  const totalFocusHours = records.reduce((sum, item) => sum + item.focusHours, 0);
  const totalFocusMinutes = Math.round(totalFocusHours * 60);
  const avgFlowDurationMinutes = Math.round(
    records.reduce((sum, item) => sum + item.avgFlowDurationMin, 0) / daysCount,
  );
  const totalContextSwitches = records.reduce(
    (sum, item) => sum + item.contextSwitches,
    0,
  );
  const totalInterruptions = records.reduce(
    (sum, item) =>
      sum +
      Object.values(item.interruptionsBySource).reduce(
        (acc, count) => acc + count,
        0,
      ),
    0,
  );
  const interruptionRate = Number((totalInterruptions / daysCount).toFixed(1));
  const avgCognitiveLoad = Math.round(
    records.reduce((sum, item) => sum + item.cognitiveLoad, 0) / daysCount,
  );

  return {
    totalFocusMinutes,
    avgFlowDurationMinutes,
    totalContextSwitches,
    interruptionRate,
    avgCognitiveLoad,
  };
}

function buildInterruptionSeries(records) {
  const sources = ['GitHub', 'Slack', 'Jira', 'VS Code'];
  const totals = { GitHub: 0, Slack: 0, Jira: 0, 'VS Code': 0 };

  records.forEach((record) => {
    sources.forEach((source) => {
      totals[source] += record.interruptionsBySource[source] || 0;
    });
  });

  return sources.map((source) => ({
    source,
    Interruptions: totals[source],
    'Avg Recovery (min)': SOURCE_RECOVERY_MINUTES[source],
  }));
}

async function checkBackendAvailability() {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 1200);
  try {
    const response = await fetch(HEALTH_URL, { signal: controller.signal });
    return response.ok;
  } catch {
    return false;
  } finally {
    clearTimeout(timer);
  }
}

/**
 * Fetch dashboard analytics for a given range ('7d' | '30d' | '90d').
 * Analytics endpoints are not yet exposed by FastAPI, so consistent sample
 * data is used and explicitly flagged as sample data.
 * @param {'7d' | '30d' | '90d'} range
 */
export async function fetchDashboardAnalytics(range = '7d') {
  const rangeMeta = getDateRangeMeta(range);
  const backendReachable = await checkBackendAvailability();

  const currentRecords = filterRecordsByDateRange(
    SAMPLE_DAILY_DATASET,
    rangeMeta.id,
    REFERENCE_DATE,
  );
  const previousRecords = getPreviousWindowRecords(
    SAMPLE_DAILY_DATASET,
    rangeMeta.id,
    REFERENCE_DATE,
  );

  const currentAgg = aggregateMetrics(currentRecords);
  const hasComparison = previousRecords.length > 0;
  const previousAgg = hasComparison ? aggregateMetrics(previousRecords) : null;

  const kpis = {
    totalFocusMinutes: currentAgg.totalFocusMinutes,
    totalFocusDelta: previousAgg
      ? computeComparisonDelta(
          currentAgg.totalFocusMinutes,
          previousAgg.totalFocusMinutes,
          false,
        )
      : null,
    avgFlowDurationMinutes: currentAgg.avgFlowDurationMinutes,
    avgFlowDelta: previousAgg
      ? computeComparisonDelta(
          currentAgg.avgFlowDurationMinutes,
          previousAgg.avgFlowDurationMinutes,
          false,
        )
      : null,
    contextSwitches: currentAgg.totalContextSwitches,
    contextSwitchesDelta: previousAgg
      ? computeComparisonDelta(
          currentAgg.totalContextSwitches,
          previousAgg.totalContextSwitches,
          true,
        )
      : null,
    interruptionRate: currentAgg.interruptionRate,
    interruptionRateDelta: previousAgg
      ? computeComparisonDelta(
          currentAgg.interruptionRate,
          previousAgg.interruptionRate,
          true,
        )
      : null,
    cognitiveLoadScore: currentAgg.avgCognitiveLoad,
  };

  const flowTrends = currentRecords.map((record) => ({
    isoDate: record.date,
    date: formatReadableDate(record.date),
    'Focus Duration (hrs)': record.focusHours,
    'Cognitive Load': record.cognitiveLoad,
  }));

  const interruptions = buildInterruptionSeries(currentRecords);
  const recentSessions = filterRecordsByDateRange(
    SAMPLE_SESSIONS,
    rangeMeta.id,
    REFERENCE_DATE,
  );

  return {
    apiEndpoint: API_BASE_URL,
    connectedToBackend: backendReachable,
    isSampleData: true,
    rangeMeta,
    kpis,
    flowTrends,
    interruptions,
    recentSessions,
  };
}
