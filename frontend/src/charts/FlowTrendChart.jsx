import { AreaChart } from '@tremor/react';
import { Activity } from 'lucide-react';
import ChartCard from '../components/ChartCard';
import { formatHours } from '../utils/formatters';
import ChartTooltip from './ChartTooltip';

const COLOR_MAP = {
  'Focus Duration (hrs)': 'bg-indigo-400',
  'Cognitive Load': 'bg-amber-400',
};

function FlowTrendTooltip(props) {
  return (
    <ChartTooltip
      {...props}
      colorMap={COLOR_MAP}
      formatValue={(name, value) =>
        name === 'Focus Duration (hrs)'
          ? formatHours(Number(value))
          : `${value} / 100`
      }
    />
  );
}

/**
 * Trend chart displaying daily Focus Duration (hrs) and Cognitive Load index.
 */
export default function FlowTrendChart({
  data = [],
  rangeLabel = 'Last 7 Days',
  isSampleData = true,
}) {
  const hasData = Array.isArray(data) && data.length > 0;

  return (
    <ChartCard
      title="Flow Duration & Cognitive Load Trend"
      subtitle={`Daily focus duration (hours) and cognitive load index · ${rangeLabel}`}
      icon={Activity}
      iconAccentClass="bg-indigo-500/15 text-indigo-400 ring-indigo-500/25"
      isSampleData={isSampleData}
      hasData={hasData}
      emptyTitle="No Flow Trend Data"
      emptyMessage={`No daily focus or cognitive load records are available for ${rangeLabel}.`}
    >
      <AreaChart
        className="h-64 w-full sm:h-72"
        data={data}
        index="date"
        categories={['Focus Duration (hrs)', 'Cognitive Load']}
        colors={['indigo', 'amber']}
        customTooltip={FlowTrendTooltip}
        yAxisWidth={46}
        showLegend
        showGridLines
        showAnimation={false}
      />
    </ChartCard>
  );
}
