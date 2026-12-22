import { memo } from 'react';
import { BarChart } from '@tremor/react';
import { BellOff } from 'lucide-react';
import ChartCard from '../components/ChartCard';
import { formatCount } from '../utils/formatters';
import ChartTooltip from './ChartTooltip';

const COLOR_MAP = {
  Interruptions: 'bg-cyan-400',
  'Avg Recovery (min)': 'bg-rose-400',
};

const CATEGORIES = ['Interruptions', 'Avg Recovery (min)'];
const COLORS = ['cyan', 'rose'];

function InterruptionTooltip(props) {
  return (
    <ChartTooltip
      {...props}
      colorMap={COLOR_MAP}
      formatValue={(name, value) =>
        name === 'Interruptions'
          ? `${formatCount(Number(value))} events`
          : `${value} min`
      }
    />
  );
}

/**
 * Breakdown of developer interruptions and average recovery time by source.
 */
function InterruptionSourceChart({
  data = [],
  rangeLabel = 'Last 7 Days',
  isSampleData = true,
}) {
  const hasData = Array.isArray(data) && data.length > 0;

  return (
    <ChartCard
      title="Interruption Distribution by Source"
      subtitle={`Events across GitHub, Slack, Jira & VS Code · ${rangeLabel}`}
      icon={BellOff}
      iconAccentClass="bg-rose-500/15 text-rose-400 ring-rose-500/25"
      isSampleData={isSampleData}
      hasData={hasData}
      emptyTitle="No Interruption Data"
      emptyMessage={`No interruption events were recorded across tracked tools for ${rangeLabel}.`}
    >
      <BarChart
        className="h-56 w-full sm:h-72 lg:h-80"
        data={data}
        index="source"
        categories={CATEGORIES}
        colors={COLORS}
        customTooltip={InterruptionTooltip}
        yAxisWidth={44}
        showLegend
        showGridLines
        showAnimation={false}
      />
    </ChartCard>
  );
}

export default memo(InterruptionSourceChart);
