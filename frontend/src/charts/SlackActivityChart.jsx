import { BarChart } from '@tremor/react';
import { MessageSquare } from 'lucide-react';
import ChartCard from '../components/ChartCard';
import { formatCount } from '../utils/formatters';
import ChartTooltip from './ChartTooltip';

const COLOR_MAP = {
  Messages: 'bg-sky-400',
  'Thread Replies': 'bg-violet-400',
  Interruptions: 'bg-rose-400',
};

function SlackTooltip(props) {
  return (
    <ChartTooltip
      {...props}
      colorMap={COLOR_MAP}
      formatValue={(_name, val) => formatCount(Number(val))}
    />
  );
}

/**
 * Slack communication patterns and notification interruptions.
 * Explicitly avoids equating message volume with engineering productivity.
 */
export default function SlackActivityChart({
  data = [],
  summary = { messages: 0, threads: 0, interruptions: 0 },
  rangeLabel = 'Last 7 Days',
  isSampleData = true,
}) {
  const hasData = Array.isArray(data) && data.length > 0;

  return (
    <ChartCard
      title="Slack Communication & Interruptions"
      subtitle={`Message distribution & notification load (not a productivity metric) · ${rangeLabel}`}
      icon={MessageSquare}
      iconAccentClass="bg-sky-500/15 text-sky-400 ring-sky-500/25"
      isSampleData={isSampleData}
      hasData={hasData}
      emptyTitle="No Slack Activity"
      emptyMessage={`No Slack communication events recorded for ${rangeLabel}.`}
      summaryItems={[
        { label: 'Messages', value: formatCount(summary.messages) },
        { label: 'Threads', value: formatCount(summary.threads) },
        {
          label: 'Interruptions',
          value: formatCount(summary.interruptions),
          valueClass: 'text-rose-300',
        },
      ]}
    >
      <BarChart
        className="h-64 w-full sm:h-72"
        data={data}
        index="date"
        categories={['Messages', 'Thread Replies', 'Interruptions']}
        colors={['sky', 'violet', 'rose']}
        customTooltip={SlackTooltip}
        yAxisWidth={40}
        showLegend
        showGridLines
        showAnimation={false}
      />
    </ChartCard>
  );
}
