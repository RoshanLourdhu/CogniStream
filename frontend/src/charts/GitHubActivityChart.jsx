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
    <ChartCard
      title="GitHub Activity"
      subtitle={`Commits, pull requests & active repositories · ${rangeLabel}`}
      icon={GitBranch}
      iconAccentClass="bg-indigo-500/15 text-indigo-400 ring-indigo-500/25"
      isSampleData={isSampleData}
      hasData={hasData}
      emptyTitle="No GitHub Activity"
      emptyMessage={`No commits or pull requests recorded for ${rangeLabel}.`}
      summaryItems={[
        { label: 'Commits', value: formatCount(summary.commits) },
        { label: 'Pull Requests', value: formatCount(summary.pullRequests) },
        { label: 'Peak Active Repos', value: formatCount(summary.maxRepos) },
      ]}
    >
      <AreaChart
        className="h-64 w-full sm:h-72"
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
    </ChartCard>
  );
}
