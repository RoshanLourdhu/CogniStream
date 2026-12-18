import { Badge, BarChart, Card, Flex, Text, Title } from '@tremor/react';
import { MessageSquare } from 'lucide-react';
import { EmptyState } from '../components/StatusState';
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
    <Card className="border border-slate-800/90 bg-slate-900/90 p-5 ring-slate-800">
      <Flex alignItems="start" justifyContent="between" className="gap-3">
        <div className="flex items-start gap-2.5">
          <span className="mt-0.5 inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-sky-500/15 text-sky-400 ring-1 ring-sky-500/25">
            <MessageSquare className="h-4 w-4" aria-hidden="true" />
          </span>
          <div>
            <Title className="text-base font-semibold text-slate-100">
              Slack Communication &amp; Interruptions
            </Title>
            <Text className="mt-0.5 text-xs text-slate-400">
              Message distribution &amp; notification load (not a productivity metric) · {rangeLabel}
            </Text>
          </div>
        </div>
        <Badge color={isSampleData ? 'amber' : 'emerald'} size="xs">
          {isSampleData ? 'Sample Data' : 'Live API'}
        </Badge>
      </Flex>

      <div className="mt-4 flex flex-wrap gap-2 text-xs">
        <span className="rounded-md border border-slate-800 bg-slate-950/70 px-2.5 py-1 text-slate-300">
          Messages: <strong className="text-slate-100">{formatCount(summary.messages)}</strong>
        </span>
        <span className="rounded-md border border-slate-800 bg-slate-950/70 px-2.5 py-1 text-slate-300">
          Threads: <strong className="text-slate-100">{formatCount(summary.threads)}</strong>
        </span>
        <span className="rounded-md border border-slate-800 bg-slate-950/70 px-2.5 py-1 text-slate-300">
          Interruptions: <strong className="text-rose-300">{formatCount(summary.interruptions)}</strong>
        </span>
      </div>

      {hasData ? (
        <BarChart
          className="mt-4 h-64 w-full sm:h-72"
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
      ) : (
        <div className="mt-4">
          <EmptyState
            compact
            title="No Slack Activity"
            message={`No Slack communication events recorded for ${rangeLabel}.`}
          />
        </div>
      )}
    </Card>
  );
}
