import { BadgeDelta, Card, Flex, Metric, Text } from '@tremor/react';

/**
 * Reusable KPI card powered by Tremor.
 */
export default function MetricCard({
  title,
  value,
  delta,
  deltaType = 'moderateIncrease',
  subtitle,
}) {
  return (
    <Card className="bg-slate-900/90 ring-slate-800 border border-slate-800/80 shadow-sm">
      <Flex alignItems="start" justifyContent="between">
        <Text className="text-slate-400 font-medium">{title}</Text>
        {delta && <BadgeDelta deltaType={deltaType} size="xs">{delta}</BadgeDelta>}
      </Flex>
      <Metric className="mt-2 text-slate-50">{value}</Metric>
      {subtitle && <Text className="mt-2 text-xs text-slate-500">{subtitle}</Text>}
    </Card>
  );
}
