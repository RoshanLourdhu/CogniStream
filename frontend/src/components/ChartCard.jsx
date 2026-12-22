import { memo } from 'react';
import { Badge, Card, Flex, Text, Title } from '@tremor/react';
import { EmptyState } from './StatusState';

/**
 * Standardized container for all CogniStream Tremor charts.
 * Ensures consistent card borders, header typography, summary pills, responsive overflow safety, and empty states.
 */
function ChartCard({
  title,
  subtitle,
  icon: Icon,
  iconAccentClass = 'bg-indigo-500/15 text-indigo-400 ring-indigo-500/25',
  isSampleData = true,
  summaryItems = [],
  hasData = true,
  emptyTitle = 'No Data Available',
  emptyMessage = 'No records were found for the selected date range.',
  children,
}) {
  return (
    <Card className="flex h-full min-w-0 flex-col justify-between rounded-xl border border-slate-800/90 bg-slate-900/90 p-4 ring-slate-800 sm:p-5">
      <div>
        <Flex alignItems="start" justifyContent="between" className="gap-3">
          <div className="flex min-w-0 items-start gap-2.5">
            {Icon && (
              <span
                className={`mt-0.5 inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ring-1 ${iconAccentClass}`}
              >
                <Icon className="h-4 w-4" aria-hidden="true" />
              </span>
            )}
            <div className="min-w-0">
              <Title className="truncate text-base font-semibold tracking-tight text-slate-100">
                {title}
              </Title>
              {subtitle && (
                <Text className="mt-0.5 text-xs leading-snug text-slate-400">
                  {subtitle}
                </Text>
              )}
            </div>
          </div>

          <Badge
            color={isSampleData ? 'amber' : 'emerald'}
            size="xs"
            className="shrink-0"
          >
            {isSampleData ? 'Sample Data' : 'Live API'}
          </Badge>
        </Flex>

        {summaryItems.length > 0 && (
          <div className="mt-4 flex flex-wrap gap-2 text-xs">
            {summaryItems.map((item) => (
              <span
                key={item.label}
                className="rounded-md border border-slate-800 bg-slate-950/70 px-2.5 py-1 text-slate-300"
              >
                {item.label}:{' '}
                <strong
                  className={`font-semibold tabular-nums ${
                    item.valueClass || 'text-slate-100'
                  }`}
                >
                  {item.value}
                </strong>
              </span>
            ))}
          </div>
        )}
      </div>

      {hasData ? (
        <div className="mt-4 min-w-0">{children}</div>
      ) : (
        <div className="mt-4">
          <EmptyState compact title={emptyTitle} message={emptyMessage} />
        </div>
      )}
    </Card>
  );
}

export default memo(ChartCard);
