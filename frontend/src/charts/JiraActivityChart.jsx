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
export default function JiraActivityChart({
  data = [],
  summary = { created: 0, completed: 0, updated: 0 },
  rangeLabel = 'Last 7 Days',
  isSampleData = true,
}) {
  const hasData = Array.isArray(data) && data.length > 0;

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
      summaryItems={[
        { label: 'Created', value: formatCount(summary.created) },
        {
          label: 'Completed',
          value: formatCount(summary.completed),
          valueClass: 'text-emerald-300',
        },
        { label: 'Updated', value: formatCount(summary.updated) },
      ]}
    >
      <BarChart
        className="h-64 w-full sm:h-72"
        data={data}
        index="date"
        categories={['Tasks Created', 'Tasks Completed', 'Issues Updated']}
        colors={['amber', 'emerald', 'indigo']}
        customTooltip={JiraTooltip}
        yAxisWidth={40}
        showLegend
        showGridLines
        showAnimation={false}
      />
    </ChartCard>
  );
}
