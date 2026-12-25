import { formatReadableDate } from './dateFilters';

const SOURCE_DISPLAY_NAMES = {
  github: 'GitHub',
  slack: 'Slack',
  jira: 'Jira',
  vscode: 'VS Code',
};

function toDisplaySource(source) {
  return SOURCE_DISPLAY_NAMES[source] || source;
}

/**
 * Adapt live FastAPI /api/v1/analytics/* responses into the dashboard view model.
 * Preserves measured values and never invents unavailable metrics.
 */
export function mapBackendAnalyticsToDashboard({
  summary,
  focus,
  contextSwitching,
  interruptions,
  sessions,
  developerAnalytics = null,
  rangeMeta,
  dateWindowLabel,
  apiEndpoint,
  healthEndpoint,
}) {
  const totalEvents = summary?.total_events ?? 0;
  const hasData = totalEvents > 0;

  const dailyTrendMap = new Map();

  (sessions?.daily_coding_duration || []).forEach((item) => {
    dailyTrendMap.set(item.date, {
      isoDate: item.date,
      date: formatReadableDate(item.date),
      'Focus Duration (hrs)': Number((item.coding_duration_minutes / 60).toFixed(2)),
      'Avg Block (min)':
        item.session_count > 0
          ? Math.round(item.coding_duration_minutes / item.session_count)
          : 0,
      'Context Switches': 0,
      'Cognitive Load': null,
    });
  });

  (interruptions?.daily_interruption_trend || []).forEach((item) => {
    const existing = dailyTrendMap.get(item.date) || {
      isoDate: item.date,
      date: formatReadableDate(item.date),
      'Focus Duration (hrs)': 0,
      'Avg Block (min)': 0,
      'Context Switches': 0,
      'Cognitive Load': null,
    };
    existing.Interruptions = item.interruption_count;
    existing.GitHub = 0;
    existing.Slack = 0;
    existing.Jira = 0;
    existing['VS Code'] = 0;
    dailyTrendMap.set(item.date, existing);
  });

  const sortedDaily = Array.from(dailyTrendMap.values()).sort((a, b) =>
    a.isoDate.localeCompare(b.isoDate),
  );

  const flowTrends = sortedDaily.map((item) => ({
    isoDate: item.isoDate,
    date: item.date,
    'Focus Duration (hrs)': item['Focus Duration (hrs)'],
  }));

  const interruptionEntries = Object.entries(
    interruptions?.interruptions_by_source || {},
  ).map(([src, count]) => ({
    source: toDisplaySource(src),
    Interruptions: count,
  }));

  const recentSessions = (sessions?.sessions || []).map((sess) => ({
    id: sess.session_id,
    date: sess.session_start.slice(0, 10),
    workspace: sess.developer_id,
    source: 'VS Code',
    durationMinutes: Math.round((sess.duration_seconds || 0) / 60),
    elapsedSpanMinutes: Math.round((sess.elapsed_span_seconds || 0) / 60),
    switches: sess.event_count,
    cognitiveLoad: null,
  }));

  const trendDays = (interruptions?.daily_interruption_trend || []).length;
  const interruptionRate =
    trendDays > 0
      ? Number(((interruptions?.interruption_count || 0) / trendDays).toFixed(1))
      : 0;

  const eventsBySource = summary?.events_by_source || {};
  const pendingMetrics = Array.from(
    new Set([
      ...(focus?.pending_metrics || []),
      ...(contextSwitching?.pending_metrics || []),
    ]),
  );

  const kpis = {
    hasData,
    totalFocusMinutes: Math.round(focus?.deep_work_duration_minutes ?? 0),
    totalFocusDelta: null,
    avgFlowDurationMinutes: Math.round(
      sessions?.average_session_duration_minutes ??
        focus?.avg_focus_session_minutes ??
        0,
    ),
    avgFlowDelta: null,
    contextSwitches: contextSwitching?.observed_source_switches ?? 0,
    contextSwitchesDelta: null,
    interruptionRate,
    interruptionRateDelta: null,
    cognitiveLoadScore: null,
    pendingMetrics,
  };

  const timeline = (developerAnalytics?.timeline || []).map((entry) => ({
    id: entry.event_id,
    date: entry.timestamp.slice(0, 10),
    timestamp: entry.timestamp,
    source: toDisplaySource(entry.source),
    eventType: entry.event_type,
    durationMinutes: Math.round((entry.duration_sec || 0) / 60),
    isInterruption: entry.is_interruption,
  }));

  const activityAnalytics = {
    overview: {
      hasData,
      totalActivities: totalEvents,
      totalActivitiesDelta: null,
      githubTotal: eventsBySource.github || 0,
      githubDelta: null,
      slackTotal: eventsBySource.slack || 0,
      slackDelta: null,
      jiraTotal: eventsBySource.jira || 0,
      jiraDelta: null,
      vscodeTotal: eventsBySource.vscode || 0,
      vscodeDelta: null,
    },
    github: {
      summary: { commits: 0, pullRequests: 0, maxRepos: 0 },
      trend: [],
    },
    slack: {
      summary: {
        messages: eventsBySource.slack || 0,
        threads: 0,
        interruptions: interruptions?.interruptions_by_source?.slack || 0,
      },
      trend: [],
    },
    jira: {
      summary: { created: 0, completed: 0, updated: eventsBySource.jira || 0 },
      trend: [],
    },
    vscode: {
      summary: {
        codingMinutes: Math.round(sessions?.total_coding_duration_minutes || 0),
        focusedMinutes: Math.round(focus?.deep_work_duration_minutes || 0),
        sessions: sessions?.total_coding_sessions || 0,
      },
      trend: [],
    },
    timeline,
    integrations: [
      {
        id: 'fastapi',
        name: 'FastAPI Analytics API',
        status: 'connected',
        description: `Connected (${summary?.storage_mode || 'session'} storage)`,
      },
    ],
  };

  return {
    apiEndpoint,
    healthEndpoint,
    connectedToBackend: true,
    backendStatusMessage: null,
    isSampleData: false,
    hasData,
    dateWindowLabel,
    rangeMeta,
    kpis,
    flowTrends,
    focusInterruptionSeries: sortedDaily,
    interruptions: interruptionEntries,
    recentSessions,
    activityAnalytics,
    liveAnalytics: {
      summary,
      focus,
      contextSwitching,
      interruptions,
      sessions,
      developerAnalytics,
    },
  };
}
