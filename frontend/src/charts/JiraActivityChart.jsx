import { memo, useMemo } from 'react';
import { BarChart } from '@tremor/react';
import { KanbanSquare } from 'lucide-react';
import ChartCard from '../components/ChartCard';
import { formatCount } from '../utils/formatters';
import ChartTooltip from './ChartTooltip';

const COLOR_MAP = {
  'Tasks Created': 'bg-amber-400',
  'Tasks Completed': 'bg-emerald-400',
  'Issues Updated': 'bg-indigo-400',
};

const CATEGORIES = ['Tasks Created', 'Tasks Completed', 'Issues Updated'];
const COLORS = ['amber', 'emerald', 'indigo'];

function JiraTooltip(props) {
  return (
    <ChartTooltip
      {...props}
      colorMap={COLOR_MAP}
      formatValue={(_name, val) => formatCount(Number(val))}
    />
  );
}

/**
 * Jira issue creation, completion, and update trends.
 */
function JiraActivityChart({
  data = [],
  summary = { created: 0, completed: 0, updated: 0 },
  rangeLabel = 'Last 7 Days',
  isSampleData = true,
}) {
  const hasData = Array.isArray(data) && data.length > 0;

  const summaryItems = useMemo(
    () => [
      { label: 'Created', value: formatCount(summary.created) },
      {
        label: 'Completed',
        value: formatCount(summary.completed),
        valueClass: 'text-emerald-300',
      },
      { label: 'Updated', value: formatCount(summary.updated) },
    ],
    [summary.created, summary.completed, summary.updated],
  );

  return (
    <ChartCard
      title="Jira Issue Activity"
      subtitle={`Tasks created, completed & issues updated · ${rangeLabel}`}
      icon={KanbanSquare}
      iconAccentClass="bg-amber-500/15 text-amber-400 ring-amber-500/25"
      isSampleData={isSampleData}
      hasData={hasData}
      emptyTitle="No Jira Activity"
      emptyMessage={`No Jira task updates recorded for ${rangeLabel}.`}
      summaryItems={summaryItems}
    >
      <BarChart
        className="h-56 w-full sm:h-72 lg:h-80"
        data={data}
        index="date"
        categories={CATEGORIES}
        colors={COLORS}
        customTooltip={JiraTooltip}
        yAxisWidth={44}
        showLegend
        showGridLines
        showAnimation={false}
      />
    </ChartCard>
  );
}

export default memo(JiraActivityChart);
