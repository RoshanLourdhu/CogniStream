import { formatReadableDate } from './dateFilters.js';

const TRACKED_SOURCES = ['GitHub', 'Slack', 'Jira', 'VS Code'];

/**
 * Filter session records by selected tool sources (e.g., "VS Code · GitHub" matches GitHub or VS Code).
 * @param {Array<object>} sessions
 * @param {string[]} selectedSources
 */
export function filterSessionsBySources(sessions, selectedSources = []) {
  if (!Array.isArray(sessions) || sessions.length === 0) return [];
  if (!Array.isArray(selectedSources) || selectedSources.length === 0) {
    return sessions;
  }

  return sessions.filter((session) => {
    const sourceText = String(session?.source || '');
    return selectedSources.some((src) => sourceText.includes(src));
  });
}

/**
 * Derive Focus Session Analytics from session records and daily focus series.
 * Distinguishes zero activity from unavailable data.
 */
export function deriveFocusSessionAnalytics({
  sessions = [],
  dailySeries = [],
  selectedSources = [],
} = {}) {
  const filteredSessions = filterSessionsBySources(sessions, selectedSources);
  const validSessions = filteredSessions.filter(
    (s) => Number.isFinite(s?.durationMinutes) && s.durationMinutes >= 0,
  );

  const validDays = Array.isArray(dailySeries)
    ? dailySeries.filter((d) => Number.isFinite(d?.['Focus Duration (hrs)']))
    : [];

  const hasSessions = validSessions.length > 0;
  const hasDailyTrends = validDays.length > 0;

  if (!hasSessions && !hasDailyTrends) {
    return {
      hasData: false,
      hasSessions: false,
      totalSessionMinutes: 0,
      avgSessionMinutes: 0,
      longestSession: null,
      sessionCount: 0,
      distribution: [],
      dailyTrends: [],
    };
  }

  const totalSessionMinutes = validSessions.reduce(
    (sum, s) => sum + s.durationMinutes,
    0,
  );
  const avgSessionMinutes = hasSessions
    ? Math.round(totalSessionMinutes / validSessions.length)
    : 0;

  const longestSession = hasSessions
    ? validSessions.reduce((best, curr) =>
        curr.durationMinutes > best.durationMinutes ? curr : best,
      )
    : null;

  const buckets = [
    { bucket: '< 60m', Sessions: 0 },
    { bucket: '60–90m', Sessions: 0 },
    { bucket: '90m+', Sessions: 0 },
  ];

  validSessions.forEach((session) => {
    if (session.durationMinutes < 60) {
      buckets[0].Sessions += 1;
    } else if (session.durationMinutes <= 90) {
      buckets[1].Sessions += 1;
    } else {
      buckets[2].Sessions += 1;
    }
  });

  const distribution = hasSessions ? buckets : [];

  const dailyTrends = validDays.map((day) => ({
    date: day.date,
    'Focus Duration (hrs)': day['Focus Duration (hrs)'],
    'Avg Block (min)': Number.isFinite(day['Avg Block (min)'])
      ? day['Avg Block (min)']
      : 0,
  }));

  return {
    hasData: true,
    hasSessions,
    totalSessionMinutes,
    avgSessionMinutes,
    longestSession: longestSession
      ? {
          id: longestSession.id,
          workspace: longestSession.workspace,
          date: formatReadableDate(longestSession.date),
          durationMinutes: longestSession.durationMinutes,
          switches: longestSession.switches,
        }
      : null,
    sessionCount: validSessions.length,
    distribution,
    dailyTrends,
  };
}

/**
 * Derive Interruption Analytics from daily source counts and timeline events.
 */
export function deriveInterruptionAnalytics({
  dailySeries = [],
  timelineEvents = [],
  selectedSources = [],
} = {}) {
  const hasFilter = Array.isArray(selectedSources) && selectedSources.length > 0;
  const activeSources = TRACKED_SOURCES.filter(
    (src) => !hasFilter || selectedSources.includes(src),
  );

  const validDays = Array.isArray(dailySeries) ? dailySeries : [];
  const totalsBySource = {};
  activeSources.forEach((src) => {
    totalsBySource[src] = 0;
  });

  const dailyTrend = validDays.map((day) => {
    const row = { date: day.date };
    activeSources.forEach((src) => {
      const val = Number.isFinite(day?.[src]) && day[src] >= 0 ? day[src] : 0;
      row[src] = val;
      totalsBySource[src] += val;
    });
    return row;
  });

  const bySource = activeSources.map((source) => ({
    source,
    Interruptions: totalsBySource[source],
  }));

  const totalInterruptions = bySource.reduce(
    (sum, item) => sum + item.Interruptions,
    0,
  );

  let topSource = null;
  if (totalInterruptions > 0) {
    const maxVal = Math.max(...bySource.map((item) => item.Interruptions));
    const leaders = bySource.filter((item) => item.Interruptions === maxVal);
    topSource = {
      label: leaders.map((l) => l.source).join(' & '),
      count: maxVal,
      sharePct: Number(((maxVal / totalInterruptions) * 100).toFixed(1)),
    };
  }

  // Categorize timeline events when available
  const validEvents = Array.isArray(timelineEvents)
    ? timelineEvents.filter(
        (ev) => ev?.category && (!hasFilter || selectedSources.includes(ev.source)),
      )
    : [];

  const categoryCounts = new Map();
  validEvents.forEach((ev) => {
    categoryCounts.set(ev.category, (categoryCounts.get(ev.category) || 0) + 1);
  });

  const categories = Array.from(categoryCounts.entries())
    .map(([category, Events]) => ({ category, Events }))
    .sort((a, b) => b.Events - a.Events);

  return {
    hasData: totalInterruptions > 0,
    totalInterruptions,
    topSource,
    bySource: totalInterruptions > 0 ? bySource : [],
    dailyTrend: totalInterruptions > 0 ? dailyTrend : [],
    categories,
    activeSources,
  };
}

/**
 * Derive Context Switching Analysis.
 * Only counts same-day chronological source transitions from timeline events
 * (never treats multi-day gaps as context switches) and summarizes session switches.
 */
export function deriveContextSwitchingAnalytics({
  dailySeries = [],
  timelineEvents = [],
  sessions = [],
  selectedSources = [],
} = {}) {
  const validDays = Array.isArray(dailySeries) ? dailySeries : [];
  const dailySwitchTrend = validDays
    .filter((d) => Number.isFinite(d?.['Context Switches']))
    .map((d) => ({
      date: d.date,
      'Context Switches': d['Context Switches'],
    }));

  const totalSwitches = dailySwitchTrend.reduce(
    (sum, d) => sum + d['Context Switches'],
    0,
  );
  const avgSwitchesPerDay =
    dailySwitchTrend.length > 0
      ? Number((totalSwitches / dailySwitchTrend.length).toFixed(1))
      : 0;

  // Analyze same-day chronological transitions between tracked tools
  const hasFilter = Array.isArray(selectedSources) && selectedSources.length > 0;
  const validEvents = Array.isArray(timelineEvents)
    ? timelineEvents.filter(
        (ev) =>
          ev?.date &&
          ev?.time &&
          TRACKED_SOURCES.includes(ev?.source) &&
          (!hasFilter || selectedSources.includes(ev.source)),
      )
    : [];

  // Group by date, sort ascending by time, and count only same-day source changes
  const eventsByDate = new Map();
  validEvents.forEach((ev) => {
    const list = eventsByDate.get(ev.date) || [];
    list.push(ev);
    eventsByDate.set(ev.date, list);
  });

  const transitionCounts = new Map();
  let sameDayTransitionTotal = 0;

  eventsByDate.forEach((dayEvents) => {
    if (dayEvents.length < 2) return;
    const sorted = [...dayEvents].sort((a, b) => a.time.localeCompare(b.time));
    for (let i = 1; i < sorted.length; i += 1) {
      const prev = sorted[i - 1];
      const curr = sorted[i];
      if (prev.source !== curr.source) {
        const key = `${prev.source} → ${curr.source}`;
        transitionCounts.set(key, (transitionCounts.get(key) || 0) + 1);
        sameDayTransitionTotal += 1;
      }
    }
  });

  const transitions = Array.from(transitionCounts.entries())
    .map(([transition, Count]) => ({ transition, Count }))
    .sort((a, b) => b.Count - a.Count);

  // Also summarize multi-tool session switch counts from session telemetry
  const filteredSessions = filterSessionsBySources(sessions, selectedSources);
  const sessionSwitchPairs = filteredSessions
    .filter((s) => Number.isFinite(s?.switches) && s.switches > 0)
    .map((s) => ({
      id: s.id,
      workspace: s.workspace,
      source: s.source,
      switches: s.switches,
    }))
    .sort((a, b) => b.switches - a.switches);

  return {
    hasData: dailySwitchTrend.length > 0 || transitions.length > 0,
    totalSwitches,
    avgSwitchesPerDay,
    dailySwitchTrend,
    sameDayTransitionTotal,
    transitions,
    sessionSwitchPairs,
  };
}

/**
 * Evaluate whether the telemetry schema supports true recovery-time calculation.
 * Never invents recovery timestamps if they do not exist in the dataset.
 */
export function deriveRecoveryAnalysis(data) {
  const timeline = data?.activityAnalytics?.timeline;
  const hasRecoveryTimestamps =
    Array.isArray(timeline) &&
    timeline.some(
      (ev) =>
        (ev?.interruptedAt && ev?.resumedFlowAt) ||
        Number.isFinite(ev?.recoveryDurationSeconds),
    );

  if (!hasRecoveryTimestamps) {
    return {
      supported: false,
      reason:
        'Per-interruption recovery timestamps (interruptedAt / resumedFlowAt) are not present in the current telemetry schema.',
      requiredFields: ['interruptedAt', 'resumedFlowAt', 'recoveryDurationSeconds'],
    };
  }

  return {
    supported: true,
    reason: null,
    requiredFields: [],
  };
}
