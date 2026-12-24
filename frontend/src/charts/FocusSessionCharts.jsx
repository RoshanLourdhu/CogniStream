import { memo, useMemo } from 'react';
import { AreaChart, BarChart } from '@tremor/react';
import { Clock, Layers } from 'lucide-react';
import ChartCard from '../components/ChartCard';
import { formatCount, formatHours, formatMinutes } from '../utils/formatters';
import ChartTooltip from './ChartTooltip';

const DIST_COLORS = { Sessions: 'bg-indigo-400' };
const DIST_CATEGORIES = ['Sessions'];
const DIST_TREMOR = ['indigo'];

const TREND_COLORS = {
  'Focus Duration (hrs)': 'bg-emerald-400',
  'Avg Block (min)': 'bg-cyan-400',
};
const TREND_CATEGORIES = ['Focus Duration (hrs)', 'Avg Block (min)'];
const TREND_TREMOR = ['emerald', 'cyan'];

function DistributionTooltip(props) {
  return (
    <ChartTooltip
      {...props}
      colorMap={DIST_COLORS}
      formatValue={(_name, val) => `${formatCount(Number(val))} sessions`}
    />
  );
}

function DailyFocusTooltip(props) {
  return (
    <ChartTooltip
      {...props}
      colorMap={TREND_COLORS}
      formatValue={(name, val) =>
        name === 'Focus Duration (hrs)'
          ? formatHours(Number(val))
          : formatMinutes(Number(val))
      }
    />
  );
}

/**
 * Bar chart showing focus session duration distribution across buckets.
 */
export const FocusDistributionChart = memo(function FocusDistributionChart({
  distribution = [],
  totalSessionMinutes = 0,
  sessionCount = 0,
  rangeLabel = 'Last 7 Days',
  isSampleData = true,
}) {
  const hasData = Array.isArray(distribution) && distribution.length > 0 && sessionCount > 0;

  const summaryItems = useMemo(
    () => [
      { label: 'Sessions', value: formatCount(sessionCount) },
      { label: 'Total Duration', value: formatMinutes(totalSessionMinutes) },
    ],
    [sessionCount, totalSessionMinutes],
  );

  return (
    <ChartCard
      title="Focus Session Distribution"
      subtitle={`Session count by uninterrupted block length · ${rangeLabel}`}
      icon={Layers}
      iconAccentClass="bg-indigo-500/15 text-indigo-400 ring-indigo-500/25"
      isSampleData={isSampleData}
      hasData={hasData}
      emptyTitle="No Focus Sessions"
      emptyMessage={`No focus session records match the active filters in ${rangeLabel}.`}
      summaryItems={summaryItems}
    >
      <BarChart
        className="h-56 w-full sm:h-72 lg:h-80"
        data={distribution}
        index="bucket"
        categories={DIST_CATEGORIES}
        colors={DIST_TREMOR}
        customTooltip={DistributionTooltip}
        yAxisWidth={44}
        showLegend
        showGridLines
        showAnimation={false}
      />
    </ChartCard>
  );
});

/**
 * Area chart showing daily focus hours and average uninterrupted block length.
 */
export const DailyFocusTrendChart = memo(function DailyFocusTrendChart({
  data = [],
  rangeLabel = 'Last 7 Days',
  isSampleData = true,
}) {
  const hasData = Array.isArray(data) && data.length > 0;

  return (
    <ChartCard
      title="Daily Focus Trends"
      subtitle={`Daily focus hours & average flow block duration · ${rangeLabel}`}
      icon={Clock}
      iconAccentClass="bg-emerald-500/15 text-emerald-400 ring-emerald-500/25"
      isSampleData={isSampleData}
      hasData={hasData}
      emptyTitle="No Daily Focus Trends"
      emptyMessage={`No daily focus telemetry was recorded for ${rangeLabel}.`}
    >
      <AreaChart
        className="h-56 w-full sm:h-72 lg:h-80"
        data={data}
        index="date"
        categories={TREND_CATEGORIES}
        colors={TREND_TREMOR}
        customTooltip={DailyFocusTooltip}
        yAxisWidth={44}
        showLegend
        showGridLines
        showAnimation={false}
      />
    </ChartCard>
  );
});
