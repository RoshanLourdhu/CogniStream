import {
  computeComparisonDelta,
  filterRecordsByDateRange,
  formatDateWindow,
  formatReadableDate,
  getDateRangeMeta,
  getPreviousWindowRecords,
} from '../utils/dateFilters';
import {
  SAMPLE_DAILY_DATASET,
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

  const interruptions = buildInterruptionSeries(currentRecords);
  const recentSessions = filterRecordsByDateRange(
    SAMPLE_SESSIONS,
    rangeMeta.id,
    SAMPLE_REFERENCE_DATE,
  );

  return {
    apiEndpoint: API_BASE_URL,
    healthEndpoint: HEALTH_URL,
    connectedToBackend: backendHealth.reachable,
    backendStatusMessage: backendHealth.reason,
    isSampleData: true,
    hasData: currentAgg.hasData,
    dateWindowLabel: formatDateWindow(rangeMeta.id, SAMPLE_REFERENCE_DATE),
    rangeMeta,
    kpis,
    flowTrends,
    interruptions,
    recentSessions,
  };
}
