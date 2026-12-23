import { memo, useMemo } from 'react';
import { DonutChart } from '@tremor/react';
import { PieChart } from 'lucide-react';
import ChartCard from '../components/ChartCard';
import { formatCount } from '../utils/formatters';
import { buildToolDistribution } from '../utils/productivityInsights';

const SOURCE_DOT_CLASSES = {
  GitHub: 'bg-indigo-400',
  Slack: 'bg-sky-400',
  Jira: 'bg-amber-400',
  'VS Code': 'bg-emerald-400',
};

const SOURCE_TREMOR_COLORS = {
  GitHub: 'indigo',
  Slack: 'sky',
  Jira: 'amber',
  'VS Code': 'emerald',
};

/**
 * Activity distribution chart comparing GitHub, Slack, Jira, and VS Code activity.
 */
function ActivityDistributionChart({
  overview,
  selectedSources = [],
  rangeLabel = 'Last 7 Days',
  isSampleData = true,
}) {
  const distribution = useMemo(
    () => buildToolDistribution(overview, selectedSources),
    [overview, selectedSources],
  );

  const hasData = distribution.length > 0;
  const totalEvents = useMemo(
    () => distribution.reduce((sum, item) => sum + item.Events, 0),
    [distribution],
  );

  const chartColors = useMemo(
    () => distribution.map((item) => SOURCE_TREMOR_COLORS[item.source] || 'slate'),
    [distribution],
  );

  const summaryItems = useMemo(
    () => [
      { label: 'Total Events', value: formatCount(totalEvents) },
      { label: 'Active Tools', value: String(distribution.length) },
    ],
    [totalEvents, distribution.length],
  );

  return (
    <ChartCard
      title="Tool Activity Distribution"
      subtitle={`Share of recorded events across GitHub, Slack, Jira & VS Code · ${rangeLabel}`}
      icon={PieChart}
      iconAccentClass="bg-cyan-500/15 text-cyan-400 ring-cyan-500/25"
      isSampleData={isSampleData}
      hasData={hasData}
      emptyTitle="No Activity Distribution"
      emptyMessage={`No tool activity records are available for ${rangeLabel}.`}
      summaryItems={summaryItems}
    >
      <div className="grid grid-cols-1 items-center gap-6 sm:grid-cols-2">
        <DonutChart
          className="h-48 w-full sm:h-56"
          data={distribution}
          category="Events"
          index="source"
          colors={chartColors}
          valueFormatter={(val) => `${formatCount(Number(val))} events`}
          showAnimation={false}
        />

        <ul className="space-y-2.5">
          {distribution.map((item) => (
            <li
              key={item.source}
              className="flex items-center justify-between rounded-lg border border-slate-800/80 bg-slate-950/60 px-3 py-2 text-xs"
            >
              <span className="flex items-center gap-2 font-medium text-slate-200">
                <span
                  className={`h-2.5 w-2.5 rounded-full ${
                    SOURCE_DOT_CLASSES[item.source] || 'bg-slate-400'
                  }`}
                  aria-hidden="true"
                />
                <span>{item.source}</span>
              </span>
              <span className="tabular-nums text-slate-300">
                <strong className="font-semibold text-slate-100">
                  {formatCount(item.Events)}
                </strong>{' '}
                <span className="text-slate-400">({item.sharePct.toFixed(1)}%)</span>
              </span>
            </li>
          ))}
        </ul>
      </div>
    </ChartCard>
  );
}

export default memo(ActivityDistributionChart);
