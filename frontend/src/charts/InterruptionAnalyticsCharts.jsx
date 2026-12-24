import { memo, useMemo } from 'react';
import { AreaChart, BarChart } from '@tremor/react';
import { BellOff, Tag } from 'lucide-react';
import ChartCard from '../components/ChartCard';
import { formatCount } from '../utils/formatters';
import ChartTooltip from './ChartTooltip';

const SOURCE_COLOR_MAP = {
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

const CAT_COLOR_MAP = { Events: 'bg-rose-400' };
const CAT_CATEGORIES = ['Events'];
const CAT_TREMOR = ['rose'];

function InterruptionTrendTooltip(props) {
  return (
    <ChartTooltip
      {...props}
      colorMap={SOURCE_COLOR_MAP}
      formatValue={(_name, val) => `${formatCount(Number(val))} events`}
    />
  );
}

function CategoryTooltip(props) {
  return (
    <ChartTooltip
      {...props}
      colorMap={CAT_COLOR_MAP}
      formatValue={(_name, val) => `${formatCount(Number(val))} events`}
    />
  );
}

/**
 * Daily interruption trends broken down by active source.
 */
export const InterruptionTrendChart = memo(function InterruptionTrendChart({
  data = [],
  activeSources = ['GitHub', 'Slack', 'Jira', 'VS Code'],
  totalInterruptions = 0,
  topSource = null,
  rangeLabel = 'Last 7 Days',
  isSampleData = true,
}) {
  const hasData = Array.isArray(data) && data.length > 0 && totalInterruptions > 0;

  const colors = useMemo(
    () => activeSources.map((src) => SOURCE_TREMOR_COLORS[src] || 'slate'),
    [activeSources],
  );

  const summaryItems = useMemo(() => {
    const items = [
      { label: 'Total Interruptions', value: formatCount(totalInterruptions) },
    ];
    if (topSource) {
      items.push({
        label: 'Top Source',
        value: `${topSource.label} (${topSource.sharePct}%)`,
        valueClass: 'text-rose-300',
      });
    }
    return items;
  }, [totalInterruptions, topSource]);

  return (
    <ChartCard
      title="Interruption Trends Over Time"
      subtitle={`Daily interruptions by source · ${rangeLabel}`}
      icon={BellOff}
      iconAccentClass="bg-rose-500/15 text-rose-400 ring-rose-500/25"
      isSampleData={isSampleData}
      hasData={hasData}
      emptyTitle="No Interruption Trends"
      emptyMessage={`No interruption events were recorded for ${rangeLabel}.`}
      summaryItems={summaryItems}
    >
      <AreaChart
        className="h-56 w-full sm:h-72 lg:h-80"
        data={data}
        index="date"
        categories={activeSources}
        colors={colors}
        customTooltip={InterruptionTrendTooltip}
        yAxisWidth={44}
        showLegend
        showGridLines
        showAnimation={false}
      />
    </ChartCard>
  );
});

/**
 * Breakdown of timeline activity categories to highlight interruption vs. flow events.
 */
export const InterruptionCategoryChart = memo(function InterruptionCategoryChart({
  categories = [],
  rangeLabel = 'Last 7 Days',
  isSampleData = true,
}) {
  const hasData = Array.isArray(categories) && categories.length > 0;

  return (
    <ChartCard
      title="Event Categories in Timeline"
      subtitle={`Categorized timeline events (including interruptions) · ${rangeLabel}`}
      icon={Tag}
      iconAccentClass="bg-amber-500/15 text-amber-400 ring-amber-500/25"
      isSampleData={isSampleData}
      hasData={hasData}
      emptyTitle="No Categorized Events"
      emptyMessage={`No categorized timeline events match the active filters in ${rangeLabel}.`}
    >
      <BarChart
        className="h-56 w-full sm:h-72 lg:h-80"
        data={categories}
        index="category"
        categories={CAT_CATEGORIES}
        colors={CAT_TREMOR}
        customTooltip={CategoryTooltip}
        yAxisWidth={44}
        showLegend
        showGridLines
        showAnimation={false}
      />
    </ChartCard>
  );
});
