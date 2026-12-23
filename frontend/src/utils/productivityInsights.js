import { formatCount, formatHours, formatMinutes, getCognitiveLoadStatus } from './formatters.js';

const TOOL_KEYS = [
  { source: 'GitHub', key: 'githubTotal' },
  { source: 'Slack', key: 'slackTotal' },
  { source: 'Jira', key: 'jiraTotal' },
  { source: 'VS Code', key: 'vscodeTotal' },
];

/**
 * Build normalized activity distribution across GitHub, Slack, Jira, and VS Code.
 * Respects active source filters and avoids division by zero.
 * @param {object | null | undefined} overview
 * @param {string[]} [selectedSources]
 * @returns {Array<{ source: string, Events: number, sharePct: number }>}
 */
export function buildToolDistribution(overview, selectedSources = []) {
  if (!overview || !overview.hasData) return [];

  const hasFilter = Array.isArray(selectedSources) && selectedSources.length > 0;
  const activeTools = TOOL_KEYS.filter(
    (item) => !hasFilter || selectedSources.includes(item.source),
  );

  const rawItems = activeTools.map((item) => ({
    source: item.source,
    Events: Number.isFinite(overview[item.key]) && overview[item.key] > 0
      ? overview[item.key]
      : 0,
  }));

  const total = rawItems.reduce((sum, item) => sum + item.Events, 0);
  if (total <= 0) return [];

  return rawItems.map((item) => ({
    source: item.source,
    Events: item.Events,
    sharePct: Number(((item.Events / total) * 100).toFixed(1)),
  }));
}

/**
 * Derive deterministic productivity insights from dashboard analytics data.
 * Never fabricates random or hardcoded metrics; handles incomplete/empty data safely.
 * @param {object | null | undefined} data
 * @param {{ selectedSources?: string[] }} [options]
 * @returns {{ hasInsights: boolean, insights: Array<{ id: string, title: string, metric: string, detail: string, category: string, tone: string }> }}
 */
export function deriveProductivityInsights(
  data,
  { selectedSources = [] } = {},
) {
  if (!data || !data.hasData) {
    return { hasInsights: false, insights: [] };
  }

  const insights = [];
  const overview = data.activityAnalytics?.overview;
  const distribution = buildToolDistribution(overview, selectedSources);
  const totalToolEvents = distribution.reduce((sum, item) => sum + item.Events, 0);

  if (distribution.length > 0 && totalToolEvents > 0) {
    const maxEvents = Math.max(...distribution.map((item) => item.Events));
    const topTools = distribution.filter((item) => item.Events === maxEvents);
    const topLabel = topTools.map((item) => item.source).join(' & ');
    const topShare = topTools[0].sharePct;

    insights.push({
      id: 'most-active-tool',
      category: 'Tool Usage',
      title: 'Most Active Developer Tool',
      metric: `${topLabel} (${topShare.toFixed(1)}%)`,
      detail: `${formatCount(maxEvents)} of ${formatCount(totalToolEvents)} recorded events originated in ${topLabel}.`,
      tone: 'indigo',
    });

    const summaryParts = distribution
      .map((item) => `${item.source} ${item.sharePct.toFixed(1)}%`)
      .join(' · ');

    insights.push({
      id: 'activity-distribution',
      category: 'Distribution',
      title: 'Activity Distribution',
      metric: `${formatCount(totalToolEvents)} events`,
      detail: summaryParts,
      tone: 'cyan',
    });
  }

  const flowTrends = Array.isArray(data.flowTrends) ? data.flowTrends : [];
  const validFlowDays = flowTrends.filter(
    (day) => Number.isFinite(day?.['Focus Duration (hrs)']),
  );

  if (validFlowDays.length > 0) {
    const totalHours = validFlowDays.reduce(
      (sum, day) => sum + day['Focus Duration (hrs)'],
      0,
    );
    const avgDailyHours = totalHours / validFlowDays.length;
    const peakDay = validFlowDays.reduce((best, curr) =>
      curr['Focus Duration (hrs)'] > best['Focus Duration (hrs)'] ? curr : best,
    );
    const avgFlowMin = data.kpis?.avgFlowDurationMinutes;
    const flowSuffix = Number.isFinite(avgFlowMin) && avgFlowMin > 0
      ? ` Mean uninterrupted block: ${formatMinutes(avgFlowMin)}.`
      : '';

    insights.push({
      id: 'focus-observation',
      category: 'Focus Time',
      title: 'Focus-Time Observation',
      metric: `${formatHours(avgDailyHours)} / day`,
      detail: `Peak focus on ${peakDay.date} (${formatHours(peakDay['Focus Duration (hrs)'])}).${flowSuffix}`,
      tone: 'emerald',
    });
  }

  const interruptions = Array.isArray(data.interruptions) ? data.interruptions : [];
  const totalInterruptions = interruptions.reduce(
    (sum, item) => sum + (Number.isFinite(item?.Interruptions) ? item.Interruptions : 0),
    0,
  );

  if (totalInterruptions > 0) {
    const topInterruption = interruptions.reduce((best, curr) =>
      (curr?.Interruptions || 0) > (best?.Interruptions || 0) ? curr : best,
    );
    const topPct = (topInterruption.Interruptions / totalInterruptions) * 100;
    const highestRecovery = interruptions.reduce((best, curr) =>
      (curr?.['Avg Recovery (min)'] || 0) > (best?.['Avg Recovery (min)'] || 0)
        ? curr
        : best,
    );

    insights.push({
      id: 'interruption-pattern',
      category: 'Interruptions',
      title: 'Interruption Pattern',
      metric: `${topInterruption.source} (${topPct.toFixed(1)}%)`,
      detail: `${formatCount(topInterruption.Interruptions)} of ${formatCount(totalInterruptions)} interruptions came from ${topInterruption.source}; ${highestRecovery.source} averaged ${highestRecovery['Avg Recovery (min)']} min recovery.`,
      tone: 'rose',
    });
  }

  const loadScore = data.kpis?.cognitiveLoadScore;
  const switches = data.kpis?.contextSwitches;
  if (Number.isFinite(loadScore) && loadScore > 0) {
    const loadStatus = getCognitiveLoadStatus(loadScore);
    const switchesDetail = Number.isFinite(switches)
      ? ` with ${formatCount(switches)} total context switches`
      : '';

    insights.push({
      id: 'metric-summary',
      category: 'Cognitive Load',
      title: 'Metric Summary',
      metric: `${Math.round(loadScore)} / 100 · ${loadStatus.label}`,
      detail: `Average cognitive load is ${loadStatus.label.toLowerCase()}${switchesDetail} in the selected window.`,
      tone: loadStatus.color,
    });
  }

  return {
    hasInsights: insights.length > 0,
    insights,
  };
}
