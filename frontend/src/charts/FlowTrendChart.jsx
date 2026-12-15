import { AreaChart, Badge, Card, Flex, Text, Title } from '@tremor/react';

/**
 * Trend chart displaying daily Focus Duration (hrs) and Cognitive Load index.
 */
export default function FlowTrendChart({
  data = [],
  rangeLabel = 'Last 7 Days',
  isSampleData = true,
}) {
  const formatTooltipValue = (value) => {
    if (typeof value !== 'number') return String(value);
    return Number.isInteger(value) ? `${value}` : `${value.toFixed(1)} hrs`;
  };

  return (
    <Card className="border border-slate-800/90 bg-slate-900/90 p-5 ring-slate-800">
      <Flex alignItems="start" justifyContent="between" className="gap-3">
        <div>
          <Title className="text-base font-semibold text-slate-100">
            Flow Duration &amp; Cognitive Load Trend
          </Title>
          <Text className="mt-1 text-xs text-slate-400">
            Daily focus duration (hours) and cognitive load index · {rangeLabel}
          </Text>
        </div>
        <Badge color={isSampleData ? 'amber' : 'emerald'} size="xs">
          {isSampleData ? 'Sample Data' : 'Live API'}
        </Badge>
      </Flex>

      <AreaChart
        className="mt-5 h-72 w-full sm:h-80"
        data={data}
        index="date"
        categories={['Focus Duration (hrs)', 'Cognitive Load']}
        colors={['indigo', 'amber']}
        valueFormatter={formatTooltipValue}
        yAxisWidth={46}
        showLegend
        showGridLines
        showAnimation
      />
    </Card>
  );
}
