import { Badge, BarChart, Card, Flex, Text, Title } from '@tremor/react';

/**
 * Breakdown of developer interruptions and average recovery time by source.
 */
export default function InterruptionSourceChart({
  data = [],
  rangeLabel = 'Last 7 Days',
  isSampleData = true,
}) {
  const formatTooltipValue = (value) => {
    if (typeof value !== 'number') return String(value);
    return `${value}`;
  };

  return (
    <Card className="border border-slate-800/90 bg-slate-900/90 p-5 ring-slate-800">
      <Flex alignItems="start" justifyContent="between" className="gap-3">
        <div>
          <Title className="text-base font-semibold text-slate-100">
            Interruption Distribution by Source
          </Title>
          <Text className="mt-1 text-xs text-slate-400">
            Events across GitHub, Slack, Jira &amp; VS Code · {rangeLabel}
          </Text>
        </div>
        <Badge color={isSampleData ? 'amber' : 'emerald'} size="xs">
          {isSampleData ? 'Sample Data' : 'Live API'}
        </Badge>
      </Flex>

      <BarChart
        className="mt-5 h-72 w-full sm:h-80"
        data={data}
        index="source"
        categories={['Interruptions', 'Avg Recovery (min)']}
        colors={['cyan', 'rose']}
        valueFormatter={formatTooltipValue}
        yAxisWidth={46}
        showLegend
        showGridLines
        showAnimation
      />
    </Card>
  );
}
