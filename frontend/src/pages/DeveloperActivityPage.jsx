import { Grid } from '@tremor/react';
import {
  Activity,
  Code2,
  GitBranch,
  KanbanSquare,
  MessageSquare,
} from 'lucide-react';
import GitHubActivityChart from '../charts/GitHubActivityChart';
import JiraActivityChart from '../charts/JiraActivityChart';
import SlackActivityChart from '../charts/SlackActivityChart';
import VsCodeActivityChart from '../charts/VsCodeActivityChart';
import ActivityTimeline from '../components/ActivityTimeline';
import IntegrationStatusCard from '../components/IntegrationStatusCard';
import MetricCard from '../components/MetricCard';
import {
  EmptyState,
  ErrorState,
  IntegrationUnavailableNotice,
  LoadingState,
} from '../components/StatusState';
import { formatCount } from '../utils/formatters';

/**
 * Developer Activity Analytics page covering GitHub, Slack, Jira, and VS Code.
 */
export default function DeveloperActivityPage({ data, loading, error, onRetry }) {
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

  if (!data || !data.activityAnalytics) {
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

  const { overview, github, slack, jira, vscode, timeline, integrations } =
    activityAnalytics;
  const rangeLabel = rangeMeta?.label || 'Last 7 Days';

  return (
    <div className="space-y-6">
      <IntegrationUnavailableNotice
        connectedToBackend={connectedToBackend}
        backendStatusMessage={backendStatusMessage}
        isSampleData={isSampleData}
        rangeLabel={rangeLabel}
        dateWindowLabel={dateWindowLabel}
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 md:grid-cols-3 xl:grid-cols-5">
        <MetricCard
          title="Total Activities"
          value={formatCount(overview.totalActivities)}
          delta={overview.totalActivitiesDelta}
          hasData={overview.hasData}
          icon={Activity}
          accentClass="bg-indigo-500/15 text-indigo-400 ring-indigo-500/25"
          subtitle={`All recorded events across ${rangeLabel}`}
        />
        <MetricCard
          title="GitHub Activity"
          value={formatCount(overview.githubTotal)}
          delta={overview.githubDelta}
          hasData={overview.hasData}
          icon={GitBranch}
          accentClass="bg-indigo-500/15 text-indigo-400 ring-indigo-500/25"
          subtitle="Commits & pull requests"
        />
        <MetricCard
          title="Slack Activity"
          value={formatCount(overview.slackTotal)}
          delta={overview.slackDelta}
          hasData={overview.hasData}
          icon={MessageSquare}
          accentClass="bg-sky-500/15 text-sky-400 ring-sky-500/25"
          subtitle="Messages & channel threads"
        />
        <MetricCard
          title="Jira Activity"
          value={formatCount(overview.jiraTotal)}
          delta={overview.jiraDelta}
          hasData={overview.hasData}
          icon={KanbanSquare}
          accentClass="bg-amber-500/15 text-amber-400 ring-amber-500/25"
          subtitle="Issues created, updated & done"
        />
        <MetricCard
          title="VS Code Activity"
          value={formatCount(overview.vscodeTotal)}
          delta={overview.vscodeDelta}
          hasData={overview.hasData}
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
            <GitHubActivityChart
              data={github.trend}
              summary={github.summary}
              rangeLabel={rangeLabel}
              isSampleData={isSampleData}
            />
            <SlackActivityChart
              data={slack.trend}
              summary={slack.summary}
              rangeLabel={rangeLabel}
              isSampleData={isSampleData}
            />
            <JiraActivityChart
              data={jira.trend}
              summary={jira.summary}
              rangeLabel={rangeLabel}
              isSampleData={isSampleData}
            />
            <VsCodeActivityChart
              data={vscode.trend}
              summary={vscode.summary}
              rangeLabel={rangeLabel}
              isSampleData={isSampleData}
            />
          </Grid>

          <Grid numItemsLg={2} className="gap-6">
            <ActivityTimeline events={timeline} rangeLabel={rangeLabel} />
            <IntegrationStatusCard integrations={integrations} />
          </Grid>
        </>
      )}
    </div>
  );
}
