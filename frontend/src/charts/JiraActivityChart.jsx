import { Badge, BarChart, Card, Flex, Text, Title } from '@tremor/react';
import { KanbanSquare } from 'lucide-react';
import { EmptyState } from '../components/StatusState';
import { formatCount } from '../utils/formatters';
import ChartTooltip from './ChartTooltip';

const COLOR_MAP = {
  'Tasks Created': 'bg-amber-400',
  'Tasks Completed': 'bg-emerald-400',
  'Issues Updated': 'bg-indigo-400',
};

function JiraTooltip(props) {
  return (
    <ChartTooltip
      {...props}
      colorMap={COLOR_MAP}
      formatValue={(_name, val) => formatCount(Number(val))}
    />
  );
}

/**
 * Jira issue creation, completion, and update trends.
 */
export default function JiraActivityChart({
  data = [],
  summary = { created: 0, completed: 0, updated: 0 },
  rangeLabel = 'Last 7 Days',
  isSampleData = true,
}) {
  const hasData = Array.isArray(data) && data.length > 0;

  return (
    <Card className="border border-slate-800/90 bg-slate-900/90 p-5 ring-slate-800">
      <Flex alignItems="start" justifyContent="between" className="gap-3">
        <div className="flex items-start gap-2.5">
          <span className="mt-0.5 inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-amber-500/15 text-amber-400 ring-1 ring-amber-500/25">
            <KanbanSquare className="h-4 w-4" aria-hidden="true" />
          </span>
          <div>
            <Title className="text-base font-semibold text-slate-100">
              Jira Issue Activity
            </Title>
            <Text className="mt-0.5 text-xs text-slate-400">
              Tasks created, completed &amp; issues updated · {rangeLabel}
            </Text>
          </div>
        </div>
        <Badge color={isSampleData ? 'amber' : 'emerald'} size="xs">
          {isSampleData ? 'Sample Data' : 'Live API'}
        </Badge>
      </Flex>

      <div className="mt-4 flex flex-wrap gap-2 text-xs">
        <span className="rounded-md border border-slate-800 bg-slate-950/70 px-2.5 py-1 text-slate-300">
          Created: <strong className="text-slate-100">{formatCount(summary.created)}</strong>
        </span>
        <span className="rounded-md border border-slate-800 bg-slate-950/70 px-2.5 py-1 text-slate-300">
          Completed: <strong className="text-emerald-300">{formatCount(summary.completed)}</strong>
        </span>
        <span className="rounded-md border border-slate-800 bg-slate-950/70 px-2.5 py-1 text-slate-300">
          Updated: <strong className="text-slate-100">{formatCount(summary.updated)}</strong>
        </span>
      </div>

      {hasData ? (
        <BarChart
          className="mt-4 h-64 w-full sm:h-72"
          data={data}
          index="date"
          categories={['Tasks Created', 'Tasks Completed', 'Issues Updated']}
          colors={['amber', 'emerald', 'indigo']}
          customTooltip={JiraTooltip}
          yAxisWidth={40}
          showLegend
          showGridLines
          showAnimation={false}
        />
      ) : (
        <div className="mt-4">
          <EmptyState
            compact
            title="No Jira Activity"
            message={`No Jira task updates recorded for ${rangeLabel}.`}
          />
        </div>
      )}
    </Card>
  );
}
