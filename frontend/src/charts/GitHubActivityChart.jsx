import { memo, useMemo } from 'react';
import { AreaChart } from '@tremor/react';
import { GitBranch } from 'lucide-react';
import ChartCard from '../components/ChartCard';
import { formatCount } from '../utils/formatters';
import ChartTooltip from './ChartTooltip';

const COLOR_MAP = {
  Commits: 'bg-indigo-400',
  'Pull Requests': 'bg-emerald-400',
  'Active Repos': 'bg-cyan-400',
};

const CATEGORIES = ['Commits', 'Pull Requests', 'Active Repos'];
const COLORS = ['indigo', 'emerald', 'cyan'];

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
function GitHubActivityChart({
  data = [],
  summary = { commits: 0, pullRequests: 0, maxRepos: 0 },
  rangeLabel = 'Last 7 Days',
  isSampleData = true,
}) {
  const hasData = Array.isArray(data) && data.length > 0;

  const summaryItems = useMemo(
    () => [
      { label: 'Commits', value: formatCount(summary.commits) },
      { label: 'Pull Requests', value: formatCount(summary.pullRequests) },
      { label: 'Peak Active Repos', value: formatCount(summary.maxRepos) },
    ],
    [summary.commits, summary.pullRequests, summary.maxRepos],
  );

  return (
    <ChartCard
      title="GitHub Activity"
      subtitle={`Commits, pull requests & active repositories · ${rangeLabel}`}
      icon={GitBranch}
      iconAccentClass="bg-indigo-500/15 text-indigo-400 ring-indigo-500/25"
      isSampleData={isSampleData}
      hasData={hasData}
      emptyTitle="No GitHub Activity"
      emptyMessage={`No commits or pull requests recorded for ${rangeLabel}.`}
      summaryItems={summaryItems}
    >
      <AreaChart
        className="h-56 w-full sm:h-72 lg:h-80"
        data={data}
        index="date"
        categories={CATEGORIES}
        colors={COLORS}
        customTooltip={GitHubTooltip}
        yAxisWidth={44}
        showLegend
        showGridLines
        showAnimation={false}
      />
    </ChartCard>
  );
}

export default memo(GitHubActivityChart);
