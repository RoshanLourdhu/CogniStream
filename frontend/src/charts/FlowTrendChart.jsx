import { AreaChart, Card, Text, Title } from '@tremor/react';

/**
 * Trend chart comparing Deep Flow hours and Cognitive Load index.
 */
export default function FlowTrendChart({ data = [] }) {
  return (
    <Card className="bg-slate-900/90 ring-slate-800 border border-slate-800/80">
      <Title className="text-slate-100">Flow State vs. Cognitive Load</Title>
      <Text className="text-slate-400">
        Daily uninterrupted deep-work hours alongside cognitive load index
      </Text>
      <AreaChart
        className="mt-5 h-72"
        data={data}
        index="date"
        categories={['Deep Flow (hrs)', 'Cognitive Load']}
        colors={['indigo', 'amber']}
        yAxisWidth={42}
        showAnimation
      />
    </Card>
  );
}
