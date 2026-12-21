import { formatReadableDate } from './dateFilters.js';

export const ACTIVITY_SOURCES = ['GitHub', 'Slack', 'Jira', 'VS Code'];

/**
 * Extract sorted unique categories from a list of timeline events.
 * @param {Array<{ category?: string }>} events
 * @returns {string[]}
 */
export function getAvailableCategories(events) {
  if (!Array.isArray(events) || events.length === 0) return [];
  const unique = new Set();
  events.forEach((event) => {
    if (event?.category) {
      unique.add(event.category);
    }
  });
  return Array.from(unique).sort((a, b) => a.localeCompare(b));
}

/**
 * Filter chronological timeline events by search query, selected sources, and category.
 * @param {Array<{ id?: string, date?: string, time?: string, source?: string, category?: string, description?: string }>} events
 * @param {{ searchQuery?: string, selectedSources?: string[], selectedCategory?: string }} filters
 */
export function filterTimelineEvents(
  events,
  { searchQuery = '', selectedSources = [], selectedCategory = 'all' } = {},
) {
  if (!Array.isArray(events) || events.length === 0) return [];

  const normalizedQuery = searchQuery.trim().toLowerCase();
  const hasSourceFilter =
    Array.isArray(selectedSources) && selectedSources.length > 0;
  const hasCategoryFilter =
    Boolean(selectedCategory) && selectedCategory !== 'all';

  return events.filter((event) => {
    if (!event) return false;

    if (hasSourceFilter && !selectedSources.includes(event.source)) {
      return false;
    }

    if (hasCategoryFilter && event.category !== selectedCategory) {
      return false;
    }

    if (normalizedQuery) {
      const searchableParts = [
        event.id,
        event.source,
        event.category,
        event.description,
        event.date,
        event.date ? formatReadableDate(event.date) : '',
        event.time,
      ];
      const matches = searchableParts.some(
        (part) =>
          typeof part === 'string' &&
          part.toLowerCase().includes(normalizedQuery),
      );
      if (!matches) return false;
    }

    return true;
  });
}

/**
 * Compute consistent KPI overview values when source filters are active.
 * When selectedSources is empty, returns the full date-range overview.
 * @param {object} overview
 * @param {string[]} selectedSources
 */
export function getFilteredActivityOverview(overview, selectedSources = []) {
  if (!overview) return null;
  if (!Array.isArray(selectedSources) || selectedSources.length === 0) {
    return overview;
  }

  const isSelected = (source) => selectedSources.includes(source);
  const githubTotal = isSelected('GitHub') ? overview.githubTotal : 0;
  const slackTotal = isSelected('Slack') ? overview.slackTotal : 0;
  const jiraTotal = isSelected('Jira') ? overview.jiraTotal : 0;
  const vscodeTotal = isSelected('VS Code') ? overview.vscodeTotal : 0;

  return {
    ...overview,
    totalActivities: githubTotal + slackTotal + jiraTotal + vscodeTotal,
    totalActivitiesDelta:
      selectedSources.length === 4 ? overview.totalActivitiesDelta : null,
    githubTotal,
    githubDelta: isSelected('GitHub') ? overview.githubDelta : null,
    slackTotal,
    slackDelta: isSelected('Slack') ? overview.slackDelta : null,
    jiraTotal,
    jiraDelta: isSelected('Jira') ? overview.jiraDelta : null,
    vscodeTotal,
    vscodeDelta: isSelected('VS Code') ? overview.vscodeDelta : null,
  };
}
