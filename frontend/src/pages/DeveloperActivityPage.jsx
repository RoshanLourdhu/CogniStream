import { memo, useCallback, useMemo, useState } from 'react';
import { Badge, Grid } from '@tremor/react';
import {
  Activity,
  Code2,
  Filter,
  FilterX,
  GitBranch,
  KanbanSquare,
  MessageSquare,
} from 'lucide-react';
import ActivityDistributionChart from '../charts/ActivityDistributionChart';
import GitHubActivityChart from '../charts/GitHubActivityChart';
import JiraActivityChart from '../charts/JiraActivityChart';
import SlackActivityChart from '../charts/SlackActivityChart';
import VsCodeActivityChart from '../charts/VsCodeActivityChart';
import ActivityTimeline from '../components/ActivityTimeline';
import IntegrationStatusCard from '../components/IntegrationStatusCard';
import MetricCard from '../components/MetricCard';
import ProductivityInsightsSection from '../components/ProductivityInsightsSection';
import {
  EmptyState,
  ErrorState,
  IntegrationUnavailableNotice,
  LoadingState,
  UpdatingIndicator,
} from '../components/StatusState';
import {
  ACTIVITY_SOURCES,
  getFilteredActivityOverview,
} from '../utils/activityFilters';
import { formatCount } from '../utils/formatters';

/**
 * Developer Activity Analytics page covering GitHub, Slack, Jira, and VS Code.
 */
function DeveloperActivityPage({
  data,
  loading,
  isUpdating = false,
  error,
  onRetry,
}) {
  const [selectedSources, setSelectedSources] = useState([]);

  const toggleSource = useCallback((source) => {
    setSelectedSources((prev) =>
      prev.includes(source)
        ? prev.filter((item) => item !== source)
        : [...prev, source],
    );
  }, []);

  const clearSources = useCallback(() => setSelectedSources([]), []);

  const overview = data?.activityAnalytics?.overview;
  const filteredOverview = useMemo(
    () => getFilteredActivityOverview(overview, selectedSources),
    [overview, selectedSources],
  );

  if (loading) {
    return (
      <LoadingState
        title="Loading Developer Activity"
        message="Aggregating telemetry across GitHub, Slack, Jira, and VS Code..."
        kpiCount={5}
      />
    );
  }

  if (error) {
    return (
      <ErrorState
        title="Failed to Load Developer Activity"
        message={error}
        onRetry={onRetry}
      />
    );
  }

  if (!data || !data.activityAnalytics || !filteredOverview) {
    return (
      <EmptyState
        title="No Developer Activity Available"
        message="Activity analytics could not be initialized for this view."
        actionLabel="Reload"
        onAction={onRetry}
      />
    );
  }

  const {
    activityAnalytics,
    rangeMeta,
    dateWindowLabel,
    isSampleData,
    connectedToBackend,
    backendStatusMessage,
    hasData,
  } = data;

  const { github, slack, jira, vscode, timeline, integrations } =
    activityAnalytics;
  const rangeLabel = rangeMeta?.label || 'Last 7 Days';
  const hasSourceFilter = selectedSources.length > 0;
  const isSourceVisible = (source) =>
    !hasSourceFilter || selectedSources.includes(source);

  return (
    <div
      className={`space-y-6 transition-opacity duration-150 ${
        isUpdating ? 'opacity-75' : 'opacity-100'
      }`}
    >
      <div className="flex flex-col gap-3">
        <IntegrationUnavailableNotice
          connectedToBackend={connectedToBackend}
          backendStatusMessage={backendStatusMessage}
          isSampleData={isSampleData}
          rangeLabel={rangeLabel}
          dateWindowLabel={dateWindowLabel}
          onRetry={onRetry}
        />
        {isUpdating && (
          <div>
            <UpdatingIndicator visible={isUpdating} />
          </div>
        )}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-800/90 bg-slate-900/70 px-4 py-3">
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-300">
            <Filter className="h-3.5 w-3.5 text-indigo-400" aria-hidden="true" />
            <span>Filter by tool:</span>
          </span>

          <div
            className="flex flex-wrap items-center gap-1.5"
            role="group"
            aria-label="Filter developer activity by tool"
          >
            <button
              type="button"
              aria-pressed={!hasSourceFilter}
              onClick={clearSources}
              className={`rounded-md px-2.5 py-1 text-xs font-medium transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 ${
                !hasSourceFilter
                  ? 'bg-indigo-600 text-white shadow-sm'
                  : 'border border-slate-800 bg-slate-950 text-slate-400 hover:text-slate-200'
              }`}
            >
              All Tools
            </button>

            {ACTIVITY_SOURCES.map((source) => {
              const isSelected = selectedSources.includes(source);
              return (
                <button
                  key={source}
                  type="button"
                  aria-pressed={isSelected}
                  onClick={() => toggleSource(source)}
                  className={`rounded-md px-2.5 py-1 text-xs font-medium transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 ${
                    isSelected
                      ? 'bg-indigo-600/25 text-indigo-200 ring-1 ring-indigo-500/50'
                      : 'border border-slate-800 bg-slate-950 text-slate-400 hover:text-slate-200'
                  }`}
                >
                  {source}
                </button>
              );
            })}
          </div>
        </div>

        <div className="flex items-center gap-2">
          {hasSourceFilter && (
            <>
              <Badge color="indigo" size="xs">
                {selectedSources.length} selected
              </Badge>
              <button
                type="button"
                onClick={clearSources}
                className="inline-flex items-center gap-1 rounded-md border border-slate-700 bg-slate-950 px-2.5 py-1 text-xs font-medium text-slate-300 transition hover:bg-slate-800 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
              >
                <FilterX className="h-3 w-3" aria-hidden="true" />
                <span>Reset</span>
              </button>
            </>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 md:grid-cols-3 xl:grid-cols-5">
        <MetricCard
          title="Total Activities"
          value={formatCount(filteredOverview.totalActivities)}
          delta={filteredOverview.totalActivitiesDelta}
          hasData={filteredOverview.hasData}
          icon={Activity}
          accentClass="bg-indigo-500/15 text-indigo-400 ring-indigo-500/25"
          subtitle={
            hasSourceFilter
              ? `Filtered across ${selectedSources.join(', ')}`
              : `All recorded events across ${rangeLabel}`
          }
        />
        <MetricCard
          title="GitHub Activity"
          value={formatCount(filteredOverview.githubTotal)}
          delta={filteredOverview.githubDelta}
          hasData={filteredOverview.hasData && isSourceVisible('GitHub')}
          icon={GitBranch}
          accentClass="bg-indigo-500/15 text-indigo-400 ring-indigo-500/25"
          subtitle="Commits & pull requests"
        />
        <MetricCard
          title="Slack Activity"
          value={formatCount(filteredOverview.slackTotal)}
          delta={filteredOverview.slackDelta}
          hasData={filteredOverview.hasData && isSourceVisible('Slack')}
          icon={MessageSquare}
          accentClass="bg-sky-500/15 text-sky-400 ring-sky-500/25"
          subtitle="Messages & channel threads"
        />
        <MetricCard
          title="Jira Activity"
          value={formatCount(filteredOverview.jiraTotal)}
          delta={filteredOverview.jiraDelta}
          hasData={filteredOverview.hasData && isSourceVisible('Jira')}
          icon={KanbanSquare}
          accentClass="bg-amber-500/15 text-amber-400 ring-amber-500/25"
          subtitle="Issues created, updated & done"
        />
        <MetricCard
          title="VS Code Activity"
          value={formatCount(filteredOverview.vscodeTotal)}
          delta={filteredOverview.vscodeDelta}
          hasData={filteredOverview.hasData && isSourceVisible('VS Code')}
          icon={Code2}
          accentClass="bg-emerald-500/15 text-emerald-400 ring-emerald-500/25"
          subtitle="Active editor coding sessions"
        />
      </div>

      {!hasData ? (
        <EmptyState
          title="No Activity in Selected Range"
          message={`No developer tool activity was recorded for ${rangeLabel}.`}
          actionLabel="Refresh"
          onAction={onRetry}
        />
      ) : (
        <>
          <Grid numItemsLg={2} className="gap-6">
            {isSourceVisible('GitHub') && (
              <GitHubActivityChart
                data={github.trend}
                summary={github.summary}
                rangeLabel={rangeLabel}
                isSampleData={isSampleData}
              />
            )}
            {isSourceVisible('Slack') && (
              <SlackActivityChart
                data={slack.trend}
                summary={slack.summary}
                rangeLabel={rangeLabel}
                isSampleData={isSampleData}
              />
            )}
            {isSourceVisible('Jira') && (
              <JiraActivityChart
                data={jira.trend}
                summary={jira.summary}
                rangeLabel={rangeLabel}
                isSampleData={isSampleData}
              />
            )}
            {isSourceVisible('VS Code') && (
              <VsCodeActivityChart
                data={vscode.trend}
                summary={vscode.summary}
                rangeLabel={rangeLabel}
                isSampleData={isSampleData}
              />
            )}
          </Grid>

          <ActivityDistributionChart
            overview={overview}
            selectedSources={selectedSources}
            rangeLabel={rangeLabel}
            isSampleData={isSampleData}
          />

          <ProductivityInsightsSection
            data={data}
            selectedSources={selectedSources}
            rangeLabel={rangeLabel}
          />

          <Grid numItemsLg={2} className="gap-6">
            <ActivityTimeline
              events={timeline}
              rangeLabel={rangeLabel}
              selectedSources={selectedSources}
              onToggleSource={toggleSource}
              onClearSources={clearSources}
            />
            <IntegrationStatusCard integrations={integrations} />
          </Grid>
        </>
      )}
    </div>
  );
}

export default memo(DeveloperActivityPage);
