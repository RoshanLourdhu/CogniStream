import { mapBackendAnalyticsToDashboard } from '../utils/analyticsAdapter';
import {
  computeComparisonDelta,
  filterRecordsByDateRange,
  formatDateWindow,
  formatReadableDate,
  getDateRangeMeta,
  getPreviousWindowRecords,
} from '../utils/dateFilters';
import {
  SAMPLE_ACTIVITY_TIMELINE,
  SAMPLE_DAILY_DATASET,
  SAMPLE_INTEGRATION_DEFINITIONS,
  SAMPLE_REFERENCE_DATE,
  SAMPLE_SESSIONS,
  SOURCE_RECOVERY_MINUTES,
} from './sampleData';

const RAW_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1';
export const API_BASE_URL = RAW_BASE_URL.replace(/\/+$/, '');
const HEALTH_URL = `${API_BASE_URL.replace(/\/api\/v1$/, '')}/health`;
const DEFAULT_TIMEOUT_MS = 1500;

export class ApiError extends Error {
  constructor(message, { status = null, code = 'NETWORK_ERROR' } = {}) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
  }
}

/**
 * Centralized JSON request helper with timeout, AbortSignal support, and normalized errors.
 * @param {string} url
 * @param {{ signal?: AbortSignal, timeoutMs?: number }} [options]
 */
async function requestJson(url, { signal, timeoutMs = DEFAULT_TIMEOUT_MS } = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  const onExternalAbort = () => controller.abort();
  if (signal) {
    if (signal.aborted) {
      clearTimeout(timer);
      throw new DOMException('Aborted', 'AbortError');
    }
    signal.addEventListener('abort', onExternalAbort, { once: true });
  }

  try {
    const response = await fetch(url, {
      headers: { Accept: 'application/json' },
      signal: controller.signal,
    });

    if (!response.ok) {
      throw new ApiError(`API responded with status ${response.status}`, {
        status: response.status,
        code: 'HTTP_ERROR',
      });
    }

    const contentType = response.headers.get('content-type') || '';
    if (!contentType.includes('application/json')) {
      return null;
    }
    return await response.json();
  } catch (error) {
    if (error?.name === 'AbortError' && signal?.aborted) {
      throw error;
    }
    if (error instanceof ApiError) {
      throw error;
    }
    throw new ApiError(
      error?.name === 'AbortError'
        ? 'Backend health check timed out.'
        : 'Unable to reach FastAPI backend.',
      { code: error?.name === 'AbortError' ? 'TIMEOUT' : 'NETWORK_ERROR' },
    );
  } finally {
    clearTimeout(timer);
    if (signal) {
      signal.removeEventListener('abort', onExternalAbort);
    }
  }
}

/**
 * Build URL query string omitting null/undefined/empty values.
 * @param {Record<string, string | number | undefined | null>} [filters]
 */
function buildQueryString(filters = {}) {
  const params = new URLSearchParams();
  Object.entries(filters).forEach(([key, value]) => {
    if (value !== undefined && value !== null && String(value).trim() !== '') {
      params.set(key, String(value));
    }
  });
  const encoded = params.toString();
  return encoded ? `?${encoded}` : '';
}

export function getAnalyticsSummary(filters = {}, options = {}) {
  const query = buildQueryString({
    developer_id: filters.developer_id,
    source: filters.source,
    start_date: filters.start_date,
    end_date: filters.end_date,
  });
  return requestJson(`${API_BASE_URL}/analytics/summary${query}`, options);
}

export function getDeveloperAnalytics(developerId, filters = {}, options = {}) {
  if (!developerId || !String(developerId).trim()) {
    throw new ApiError('developerId is required.', { code: 'VALIDATION_ERROR' });
  }
  const query = buildQueryString({
    source: filters.source,
    start_date: filters.start_date,
    end_date: filters.end_date,
    limit: filters.limit,
  });
  return requestJson(
    `${API_BASE_URL}/analytics/developer/${encodeURIComponent(developerId.trim())}${query}`,
    options,
  );
}

export function getFocusAnalytics(filters = {}, options = {}) {
  const query = buildQueryString({
    developer_id: filters.developer_id,
    start_date: filters.start_date,
    end_date: filters.end_date,
  });
  return requestJson(`${API_BASE_URL}/analytics/focus${query}`, options);
}

export function getContextSwitchingAnalytics(filters = {}, options = {}) {
  const query = buildQueryString({
    developer_id: filters.developer_id,
    start_date: filters.start_date,
    end_date: filters.end_date,
  });
  return requestJson(`${API_BASE_URL}/analytics/context-switching${query}`, options);
}

export function getInterruptionAnalytics(filters = {}, options = {}) {
  const query = buildQueryString({
    developer_id: filters.developer_id,
    source: filters.source,
    start_date: filters.start_date,
    end_date: filters.end_date,
  });
  return requestJson(`${API_BASE_URL}/analytics/interruptions${query}`, options);
}

export function getCodingSessionsAnalytics(filters = {}, options = {}) {
  const query = buildQueryString({
    developer_id: filters.developer_id,
    start_date: filters.start_date,
    end_date: filters.end_date,
    limit: filters.limit,
  });
  return requestJson(`${API_BASE_URL}/analytics/sessions${query}`, options);
}

/**
 * Probe FastAPI /health endpoint without inventing analytics endpoints.
 * @param {{ signal?: AbortSignal }} [options]
 * @returns {Promise<{ reachable: boolean, reason: string | null }>}
 */
export async function checkBackendAvailability({ signal } = {}) {
  try {
    await requestJson(HEALTH_URL, { signal, timeoutMs: DEFAULT_TIMEOUT_MS });
    return { reachable: true, reason: null };
  } catch (error) {
    if (error?.name === 'AbortError' && signal?.aborted) {
      throw error;
    }
    return {
      reachable: false,
      reason: error?.message || 'Backend service unavailable.',
    };
  }
}

function aggregateMetrics(records) {
  if (!records || records.length === 0) {
    return {
      hasData: false,
      totalFocusMinutes: 0,
      avgFlowDurationMinutes: 0,
      totalContextSwitches: 0,
      interruptionRate: 0,
      avgCognitiveLoad: 0,
    };
  }

  const daysCount = records.length;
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
    hasData: true,
    totalFocusMinutes,
    avgFlowDurationMinutes,
    totalContextSwitches,
    interruptionRate,
    avgCognitiveLoad,
  };
}

function buildInterruptionSeries(records) {
  if (!records || records.length === 0) return [];

  const sources = ['GitHub', 'Slack', 'Jira', 'VS Code'];
  const totals = { GitHub: 0, Slack: 0, Jira: 0, 'VS Code': 0 };

  records.forEach((record) => {
    sources.forEach((source) => {
      totals[source] += record.interruptionsBySource[source] || 0;
    });
  });

  const hasAnyInterruptions = Object.values(totals).some((count) => count > 0);
  if (!hasAnyInterruptions) return [];

  return sources.map((source) => ({
    source,
    Interruptions: totals[source],
    'Avg Recovery (min)': SOURCE_RECOVERY_MINUTES[source],
  }));
}

function aggregateToolActivity(records) {
  if (!records || records.length === 0) {
    return {
      hasData: false,
      totalActivities: 0,
      githubTotal: 0,
      slackTotal: 0,
      jiraTotal: 0,
      vscodeTotal: 0,
      githubSummary: { commits: 0, pullRequests: 0, maxRepos: 0 },
      slackSummary: { messages: 0, threads: 0, interruptions: 0 },
      jiraSummary: { created: 0, completed: 0, updated: 0 },
      vscodeSummary: { codingMinutes: 0, focusedMinutes: 0, sessions: 0 },
    };
  }

  let githubTotal = 0;
  let slackTotal = 0;
  let jiraTotal = 0;
  let vscodeTotal = 0;

  let commits = 0;
  let pullRequests = 0;
  let maxRepos = 0;

  let messages = 0;
  let threads = 0;
  let slackInterruptions = 0;

  let created = 0;
  let completed = 0;
  let updated = 0;

  let codingHours = 0;
  let focusedHours = 0;
  let sessions = 0;

  records.forEach((record) => {
    const tool = record.toolActivity;
    if (!tool) return;

    commits += tool.github.commits;
    pullRequests += tool.github.pullRequests;
    maxRepos = Math.max(maxRepos, tool.github.activeRepos);
    githubTotal += tool.github.totalEvents;

    messages += tool.slack.messages;
    threads += tool.slack.threads;
    slackInterruptions += tool.slack.interruptions;
    slackTotal += tool.slack.totalEvents;

    created += tool.jira.created;
    completed += tool.jira.completed;
    updated += tool.jira.updated;
    jiraTotal += tool.jira.totalEvents;

    codingHours += tool.vscode.codingHours;
    focusedHours += tool.vscode.focusedCodingHours;
    sessions += tool.vscode.sessions;
    vscodeTotal += tool.vscode.totalEvents;
  });

  return {
    hasData: true,
    totalActivities: githubTotal + slackTotal + jiraTotal + vscodeTotal,
    githubTotal,
    slackTotal,
    jiraTotal,
    vscodeTotal,
    githubSummary: { commits, pullRequests, maxRepos },
    slackSummary: { messages, threads, interruptions: slackInterruptions },
    jiraSummary: { created, completed, updated },
    vscodeSummary: {
      codingMinutes: Math.round(codingHours * 60),
      focusedMinutes: Math.round(focusedHours * 60),
      sessions,
    },
  };
}

function buildActivityAnalytics(currentRecords, previousRecords, rangeId, backendReachable) {
  const currentToolAgg = aggregateToolActivity(currentRecords);
  const prevToolAgg =
    currentToolAgg.hasData && previousRecords.length > 0
      ? aggregateToolActivity(previousRecords)
      : null;

  const overview = {
    hasData: currentToolAgg.hasData,
    totalActivities: currentToolAgg.totalActivities,
    totalActivitiesDelta: prevToolAgg
      ? computeComparisonDelta(
          currentToolAgg.totalActivities,
          prevToolAgg.totalActivities,
          false,
        )
      : null,
    githubTotal: currentToolAgg.githubTotal,
    githubDelta: prevToolAgg
      ? computeComparisonDelta(currentToolAgg.githubTotal, prevToolAgg.githubTotal, false)
      : null,
    slackTotal: currentToolAgg.slackTotal,
    slackDelta: prevToolAgg
      ? computeComparisonDelta(currentToolAgg.slackTotal, prevToolAgg.slackTotal, false)
      : null,
    jiraTotal: currentToolAgg.jiraTotal,
    jiraDelta: prevToolAgg
      ? computeComparisonDelta(currentToolAgg.jiraTotal, prevToolAgg.jiraTotal, false)
      : null,
    vscodeTotal: currentToolAgg.vscodeTotal,
    vscodeDelta: prevToolAgg
      ? computeComparisonDelta(currentToolAgg.vscodeTotal, prevToolAgg.vscodeTotal, false)
      : null,
  };

  const githubTrend = currentRecords.map((record) => ({
    date: formatReadableDate(record.date),
    Commits: record.toolActivity.github.commits,
    'Pull Requests': record.toolActivity.github.pullRequests,
    'Active Repos': record.toolActivity.github.activeRepos,
  }));

  const slackTrend = currentRecords.map((record) => ({
    date: formatReadableDate(record.date),
    Messages: record.toolActivity.slack.messages,
    'Thread Replies': record.toolActivity.slack.threads,
    Interruptions: record.toolActivity.slack.interruptions,
  }));

  const jiraTrend = currentRecords.map((record) => ({
    date: formatReadableDate(record.date),
    'Tasks Created': record.toolActivity.jira.created,
    'Tasks Completed': record.toolActivity.jira.completed,
    'Issues Updated': record.toolActivity.jira.updated,
  }));

  const vscodeTrend = currentRecords.map((record) => ({
    date: formatReadableDate(record.date),
    'Coding Duration (hrs)': record.toolActivity.vscode.codingHours,
    'Focused Coding (hrs)': record.toolActivity.vscode.focusedCodingHours,
  }));

  const timeline = filterRecordsByDateRange(
    SAMPLE_ACTIVITY_TIMELINE,
    rangeId,
    SAMPLE_REFERENCE_DATE,
  );

  // Never claim any external integration is live unless verified via live endpoints.
  const integrations = SAMPLE_INTEGRATION_DEFINITIONS.map((item) => ({
    ...item,
    status: backendReachable ? item.status : item.status === 'connected' ? 'unavailable' : item.status,
  }));

  return {
    overview,
    github: {
      summary: currentToolAgg.githubSummary,
      trend: githubTrend,
    },
    slack: {
      summary: currentToolAgg.slackSummary,
      trend: slackTrend,
    },
    jira: {
      summary: currentToolAgg.jiraSummary,
      trend: jiraTrend,
    },
    vscode: {
      summary: currentToolAgg.vscodeSummary,
      trend: vscodeTrend,
    },
    timeline,
    integrations,
  };
}

/**
 * Fetch dashboard analytics for a given range ('7d' | '30d' | '90d').
 * Keeps sample data clearly separated from live API status until FastAPI
 * analytics endpoints are implemented.
 * @param {'7d' | '30d' | '90d'} range
 * @param {{ signal?: AbortSignal, simulateError?: boolean }} [options]
 */
export async function fetchDashboardAnalytics(
  range = '7d',
  { signal, simulateError = false } = {},
) {
  if (simulateError) {
    throw new ApiError(
      'Unable to load CogniStream analytics. Please check your connection and retry.',
      { code: 'SIMULATED_ERROR' },
    );
  }

  const rangeMeta = getDateRangeMeta(range);
  const backendHealth = await checkBackendAvailability({ signal });

  let liveFallbackReason = backendHealth.reason;

  if (backendHealth.reachable) {
    try {
      const end = new Date();
      const start = new Date(end.getTime() - (rangeMeta.days - 1) * 86400000);
      const filters = {
        start_date: start.toISOString(),
        end_date: end.toISOString(),
      };
      const reqOptions = { signal, timeoutMs: 3000 };

      const [summary, focus, contextSwitching, interruptions, sessions] =
        await Promise.all([
          getAnalyticsSummary(filters, reqOptions),
          getFocusAnalytics(filters, reqOptions),
          getContextSwitchingAnalytics(filters, reqOptions),
          getInterruptionAnalytics(filters, reqOptions),
          getCodingSessionsAnalytics(filters, reqOptions),
        ]);

      let developerAnalytics = null;
      if (summary?.active_developers?.length > 0) {
        developerAnalytics = await getDeveloperAnalytics(
          summary.active_developers[0],
          filters,
          reqOptions,
        );
      }

      return mapBackendAnalyticsToDashboard({
        summary,
        focus,
        contextSwitching,
        interruptions,
        sessions,
        developerAnalytics,
        rangeMeta,
        dateWindowLabel: formatDateWindow(
          rangeMeta.id,
          end.toISOString().slice(0, 10),
        ),
        apiEndpoint: API_BASE_URL,
        healthEndpoint: HEALTH_URL,
      });
    } catch (error) {
      if (error?.name === 'AbortError' && signal?.aborted) {
        throw error;
      }
      liveFallbackReason =
        error?.message || 'Analytics API request failed; showing sample data.';
    }
  }

  const currentRecords = filterRecordsByDateRange(
    SAMPLE_DAILY_DATASET,
    rangeMeta.id,
    SAMPLE_REFERENCE_DATE,
  );
  const previousRecords = getPreviousWindowRecords(
    SAMPLE_DAILY_DATASET,
    rangeMeta.id,
    SAMPLE_REFERENCE_DATE,
  );

  const currentAgg = aggregateMetrics(currentRecords);
  const hasComparison = currentAgg.hasData && previousRecords.length > 0;
  const previousAgg = hasComparison ? aggregateMetrics(previousRecords) : null;

  const kpis = {
    hasData: currentAgg.hasData,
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

  const focusInterruptionSeries = currentRecords.map((record) => ({
    isoDate: record.date,
    date: formatReadableDate(record.date),
    'Focus Duration (hrs)': record.focusHours,
    'Avg Block (min)': record.avgFlowDurationMin,
    'Context Switches': record.contextSwitches,
    GitHub: record.interruptionsBySource.GitHub || 0,
    Slack: record.interruptionsBySource.Slack || 0,
    Jira: record.interruptionsBySource.Jira || 0,
    'VS Code': record.interruptionsBySource['VS Code'] || 0,
  }));

  const interruptions = buildInterruptionSeries(currentRecords);
  const recentSessions = filterRecordsByDateRange(
    SAMPLE_SESSIONS,
    rangeMeta.id,
    SAMPLE_REFERENCE_DATE,
  );

  const activityAnalytics = buildActivityAnalytics(
    currentRecords,
    previousRecords,
    rangeMeta.id,
    backendHealth.reachable,
  );

  return {
    apiEndpoint: API_BASE_URL,
    healthEndpoint: HEALTH_URL,
    connectedToBackend: backendHealth.reachable,
    backendStatusMessage: liveFallbackReason,
    isSampleData: true,
    hasData: currentAgg.hasData,
    dateWindowLabel: formatDateWindow(rangeMeta.id, SAMPLE_REFERENCE_DATE),
    rangeMeta,
    kpis,
    flowTrends,
    focusInterruptionSeries,
    interruptions,
    recentSessions,
    activityAnalytics,
  };
}
