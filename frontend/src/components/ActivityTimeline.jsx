import { memo, useMemo, useState } from 'react';
import { Badge, Card, Text, Title } from '@tremor/react';
import {
  Clock,
  Code2,
  FilterX,
  GitBranch,
  KanbanSquare,
  MessageSquare,
  Search,
  X,
} from 'lucide-react';
import {
  ACTIVITY_SOURCES,
  filterTimelineEvents,
  getAvailableCategories,
} from '../utils/activityFilters';
import { formatReadableDate } from '../utils/dateFilters';
import { EmptyState } from './StatusState';

const SOURCE_CONFIG = {
  GitHub: {
    icon: GitBranch,
    accent: 'bg-indigo-500/15 text-indigo-400 ring-indigo-500/30',
    badgeColor: 'indigo',
  },
  Slack: {
    icon: MessageSquare,
    accent: 'bg-sky-500/15 text-sky-400 ring-sky-500/30',
    badgeColor: 'sky',
  },
  Jira: {
    icon: KanbanSquare,
    accent: 'bg-amber-500/15 text-amber-400 ring-amber-500/30',
    badgeColor: 'amber',
  },
  'VS Code': {
    icon: Code2,
    accent: 'bg-emerald-500/15 text-emerald-400 ring-emerald-500/30',
    badgeColor: 'emerald',
  },
};

/**
 * Chronological developer activity timeline with search, source, and category filters.
 */
function ActivityTimeline({
  events = [],
  rangeLabel = 'Last 7 Days',
  selectedSources: controlledSources,
  onToggleSource,
  onClearSources,
}) {
  const [searchQuery, setSearchQuery] = useState('');
  const [internalSources, setInternalSources] = useState([]);
  const [selectedCategory, setSelectedCategory] = useState('all');

  const isControlledSources = Array.isArray(controlledSources);
  const activeSources = isControlledSources ? controlledSources : internalSources;

  const availableCategories = useMemo(
    () => getAvailableCategories(events),
    [events],
  );

  const effectiveCategory =
    selectedCategory === 'all' || availableCategories.includes(selectedCategory)
      ? selectedCategory
      : 'all';

  const filteredEvents = useMemo(
    () =>
      filterTimelineEvents(events, {
        searchQuery,
        selectedSources: activeSources,
        selectedCategory: effectiveCategory,
      }),
    [events, searchQuery, activeSources, effectiveCategory],
  );

  const hasActiveFilters =
    searchQuery.trim().length > 0 ||
    activeSources.length > 0 ||
    effectiveCategory !== 'all';

  const handleToggleSource = (source) => {
    if (isControlledSources && onToggleSource) {
      onToggleSource(source);
      return;
    }
    setInternalSources((prev) =>
      prev.includes(source)
        ? prev.filter((item) => item !== source)
        : [...prev, source],
    );
  };

  const handleClearAllSources = () => {
    if (isControlledSources && onClearSources) {
      onClearSources();
      return;
    }
    setInternalSources([]);
  };

  const handleClearAllFilters = () => {
    setSearchQuery('');
    setSelectedCategory('all');
    handleClearAllSources();
  };

  return (
    <Card className="rounded-xl border border-slate-800/90 bg-slate-900/90 p-5 ring-slate-800">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <Title className="text-base font-semibold tracking-tight text-slate-100">
            Activity Timeline
          </Title>
          <Text className="mt-1 text-xs text-slate-400">
            Chronological developer events across tracked tools · {rangeLabel}
          </Text>
        </div>
        <Badge color="slate" size="xs" className="tabular-nums">
          {hasActiveFilters
            ? `${filteredEvents.length} of ${events.length} events`
            : `${events.length} events`}
        </Badge>
      </div>

      {events.length > 0 && (
        <div className="mt-4 space-y-3 rounded-xl border border-slate-800/80 bg-slate-950/60 p-3">
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
            <div className="relative flex-1">
              <Search
                className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-500"
                aria-hidden="true"
              />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search descriptions, source, category, or ID..."
                aria-label="Search activity timeline"
                className="w-full rounded-lg border border-slate-800 bg-slate-900 py-1.5 pl-8 pr-8 text-xs text-slate-100 placeholder:text-slate-500 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
              />
              {searchQuery && (
                <button
                  type="button"
                  onClick={() => setSearchQuery('')}
                  aria-label="Clear search query"
                  className="absolute right-2 top-1/2 -translate-y-1/2 rounded p-0.5 text-slate-400 hover:text-slate-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              )}
            </div>

            {availableCategories.length > 0 && (
              <select
                value={effectiveCategory}
                onChange={(e) => setSelectedCategory(e.target.value)}
                aria-label="Filter by activity category"
                className="rounded-lg border border-slate-800 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-200 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500 sm:w-44"
              >
                <option value="all">All Categories</option>
                {availableCategories.map((category) => (
                  <option key={category} value={category}>
                    {category}
                  </option>
                ))}
              </select>
            )}
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2">
            <div
              className="flex flex-wrap items-center gap-1.5"
              role="group"
              aria-label="Filter timeline by source"
            >
              <button
                type="button"
                aria-pressed={activeSources.length === 0}
                onClick={handleClearAllSources}
                className={`rounded-md px-2.5 py-1 text-xs font-medium transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 ${
                  activeSources.length === 0
                    ? 'bg-indigo-600 text-white'
                    : 'border border-slate-800 bg-slate-900 text-slate-400 hover:text-slate-200'
                }`}
              >
                All
              </button>
              {ACTIVITY_SOURCES.map((source) => {
                const isSelected = activeSources.includes(source);
                return (
                  <button
                    key={source}
                    type="button"
                    aria-pressed={isSelected}
                    onClick={() => handleToggleSource(source)}
                    className={`rounded-md px-2.5 py-1 text-xs font-medium transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 ${
                      isSelected
                        ? 'bg-indigo-600/25 text-indigo-200 ring-1 ring-indigo-500/50'
                        : 'border border-slate-800 bg-slate-900 text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    {source}
                  </button>
                );
              })}
            </div>

            {hasActiveFilters && (
              <button
                type="button"
                onClick={handleClearAllFilters}
                className="inline-flex items-center gap-1 rounded-md border border-slate-700 bg-slate-900 px-2.5 py-1 text-xs font-medium text-slate-300 transition hover:bg-slate-800 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
              >
                <FilterX className="h-3 w-3" aria-hidden="true" />
                <span>Clear filters</span>
              </button>
            )}
          </div>
        </div>
      )}

      {events.length === 0 ? (
        <div className="mt-4">
          <EmptyState
            compact
            title="No Timeline Events"
            message={`No chronological activity events were recorded for ${rangeLabel}.`}
          />
        </div>
      ) : filteredEvents.length === 0 ? (
        <div className="mt-4">
          <EmptyState
            compact
            title="No Matching Activities"
            message="No timeline events match your current search, source, or category filters."
            actionLabel="Clear filters"
            onAction={handleClearAllFilters}
          />
        </div>
      ) : (
        <ol className="mt-5 space-y-3">
          {filteredEvents.map((event) => {
            const cfg = SOURCE_CONFIG[event.source] || SOURCE_CONFIG['VS Code'];
            const Icon = cfg.icon;
            return (
              <li
                key={event.id}
                className="flex items-start gap-3 rounded-xl border border-slate-800/80 bg-slate-950/60 p-3.5"
              >
                <span
                  className={`mt-0.5 inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ring-1 ${cfg.accent}`}
                >
                  <Icon className="h-4 w-4" aria-hidden="true" />
                </span>

                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-medium text-slate-100">
                        {event.source}
                      </span>
                      <Badge color={cfg.badgeColor} size="xs">
                        {event.category}
                      </Badge>
                    </div>
                    <span className="inline-flex items-center gap-1 text-xs tabular-nums text-slate-400">
                      <Clock className="h-3 w-3" aria-hidden="true" />
                      <span>
                        {formatReadableDate(event.date)} · {event.time}
                      </span>
                    </span>
                  </div>
                  <p className="mt-1.5 text-xs leading-relaxed text-slate-300">
                    {event.description}
                  </p>
                </div>
              </li>
            );
          })}
        </ol>
      )}
    </Card>
  );
}

export default memo(ActivityTimeline);
