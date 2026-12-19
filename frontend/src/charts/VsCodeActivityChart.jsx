import { AreaChart } from '@tremor/react';
import { Code2 } from 'lucide-react';
import ChartCard from '../components/ChartCard';
import { formatCount, formatHours, formatMinutes } from '../utils/formatters';
import ChartTooltip from './ChartTooltip';

const COLOR_MAP = {
  'Coding Duration (hrs)': 'bg-cyan-400',
  'Focused Coding (hrs)': 'bg-emerald-400',
};

function VsCodeTooltip(props) {
  return (
    <ChartTooltip
      {...props}
      colorMap={COLOR_MAP}
      formatValue={(_name, val) => formatHours(Number(val))}
    />
  );
}

/**
 * VS Code coding duration, focused coding periods, and active session counts.
 */
export default function VsCodeActivityChart({
  data = [],
  summary = { codingMinutes: 0, focusedMinutes: 0, sessions: 0 },
  rangeLabel = 'Last 7 Days',
  isSampleData = true,
}) {
  const hasData = Array.isArray(data) && data.length > 0;

  return (
    <ChartCard
      title="VS Code Editor Activity"
      subtitle={`Total coding duration vs. focused coding periods · ${rangeLabel}`}
      icon={Code2}
      iconAccentClass="bg-emerald-500/15 text-emerald-400 ring-emerald-500/25"
      isSampleData={isSampleData}
      hasData={hasData}
      emptyTitle="No VS Code Activity"
      emptyMessage={`No editor sessions recorded for ${rangeLabel}.`}
      summaryItems={[
        { label: 'Total Coding', value: formatMinutes(summary.codingMinutes) },
        {
          label: 'Focused',
          value: formatMinutes(summary.focusedMinutes),
          valueClass: 'text-emerald-300',
        },
        { label: 'Sessions', value: formatCount(summary.sessions) },
      ]}
    >
      <AreaChart
        className="h-64 w-full sm:h-72"
        data={data}
        index="date"
        categories={['Coding Duration (hrs)', 'Focused Coding (hrs)']}
        colors={['cyan', 'emerald']}
        customTooltip={VsCodeTooltip}
        yAxisWidth={42}
        showLegend
        showGridLines
        showAnimation={false}
      />
    </ChartCard>
  );
}
