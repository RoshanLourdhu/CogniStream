import { AreaChart, Badge, Card, Flex, Text, Title } from '@tremor/react';
import { GitBranch } from 'lucide-react';
import { EmptyState } from '../components/StatusState';
import { formatCount } from '../utils/formatters';
import ChartTooltip from './ChartTooltip';

const COLOR_MAP = {
  Commits: 'bg-indigo-400',
  'Pull Requests': 'bg-emerald-400',
  'Active Repos': 'bg-cyan-400',
};

function GitHubTooltip(props) {
  return (
    <ChartTooltip
      {...props}
      colorMap={COLOR_MAP}
      formatValue={(_name, val) => formatCount(Number(val))}
    />
  );
}

/**
 * GitHub commit, pull request, and repository contribution trends.
 */
export default function GitHubActivityChart({
  data = [],
  summary = { commits: 0, pullRequests: 0, maxRepos: 0 },
  rangeLabel = 'Last 7 Days',
  isSampleData = true,
}) {
  const hasData = Array.isArray(data) && data.length > 0;

  return (
    <Card className="border border-slate-800/90 bg-slate-900/90 p-5 ring-slate-800">
      <Flex alignItems="start" justifyContent="between" className="gap-3">
        <div className="flex items-start gap-2.5">
          <span className="mt-0.5 inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-500/15 text-indigo-400 ring-1 ring-indigo-500/25">
            <GitBranch className="h-4 w-4" aria-hidden="true" />
          </span>
          <div>
            <Title className="text-base font-semibold text-slate-100">
              GitHub Activity
            </Title>
            <Text className="mt-0.5 text-xs text-slate-400">
              Commits, pull requests &amp; active repositories · {rangeLabel}
            </Text>
          </div>
        </div>
        <Badge color={isSampleData ? 'amber' : 'emerald'} size="xs">
          {isSampleData ? 'Sample Data' : 'Live API'}
        </Badge>
      </Flex>

      <div className="mt-4 flex flex-wrap gap-2 text-xs">
        <span className="rounded-md border border-slate-800 bg-slate-950/70 px-2.5 py-1 text-slate-300">
          Commits: <strong className="text-slate-100">{formatCount(summary.commits)}</strong>
        </span>
        <span className="rounded-md border border-slate-800 bg-slate-950/70 px-2.5 py-1 text-slate-300">
          Pull Requests: <strong className="text-slate-100">{formatCount(summary.pullRequests)}</strong>
        </span>
        <span className="rounded-md border border-slate-800 bg-slate-950/70 px-2.5 py-1 text-slate-300">
          Peak Active Repos: <strong className="text-slate-100">{formatCount(summary.maxRepos)}</strong>
        </span>
      </div>

      {hasData ? (
        <AreaChart
          className="mt-4 h-64 w-full sm:h-72"
          data={data}
          index="date"
          categories={['Commits', 'Pull Requests', 'Active Repos']}
          colors={['indigo', 'emerald', 'cyan']}
          customTooltip={GitHubTooltip}
          yAxisWidth={40}
          showLegend
          showGridLines
          showAnimation={false}
        />
      ) : (
        <div className="mt-4">
          <EmptyState
            compact
            title="No GitHub Activity"
            message={`No commits or pull requests recorded for ${rangeLabel}.`}
          />
        </div>
      )}
    </Card>
  );
}
