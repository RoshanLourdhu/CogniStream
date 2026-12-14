import { BarChart, Card, Text, Title } from '@tremor/react';

/**
 * Breakdown of developer interruptions and average recovery time by source.
 */
export default function InterruptionSourceChart({ data = [] }) {
  return (
    <Card className="bg-slate-900/90 ring-slate-800 border border-slate-800/80">
      <Title className="text-slate-100">Interruptions by Source</Title>
      <Text className="text-slate-400">
        Interruption count and average context-recovery minutes
      </Text>
      <BarChart
        className="mt-5 h-72"
        data={data}
        index="source"
        categories={['Count', 'Recovery (min)']}
        colors={['cyan', 'rose']}
        yAxisWidth={42}
        showAnimation
      />
    </Card>
  );
}
