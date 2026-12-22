import { memo } from 'react';
import { Badge, BadgeDelta, Card, Flex, Metric, Text } from '@tremor/react';

/**
 * Reusable KPI card powered by Tremor with Lucide icon and valid comparison badge.
 */
function MetricCard({
  title,
  value,
  delta,
  subtitle,
  hasData = true,
  icon: Icon,
  accentClass = 'bg-indigo-500/15 text-indigo-400 ring-indigo-500/25',
}) {
  return (
    <Card className="flex h-full min-w-0 flex-col justify-between rounded-xl border border-slate-800/90 bg-slate-900/90 p-4 ring-slate-800 transition-colors hover:border-slate-700/90 sm:p-5">
      <div>
        <Flex alignItems="center" justifyContent="between" className="gap-2">
          <div className="flex min-w-0 items-center gap-2.5">
            {Icon && (
              <span
                className={`inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ring-1 ${accentClass}`}
              >
                <Icon className="h-4 w-4" aria-hidden="true" />
              </span>
            )}
            <Text className="truncate text-sm font-medium text-slate-300">
              {title}
            </Text>
          </div>
          {hasData && delta?.text ? (
            <BadgeDelta
              deltaType={delta.deltaType}
              size="xs"
              className="shrink-0"
            >
              {delta.text}
            </BadgeDelta>
          ) : hasData ? (
            <Badge color="slate" size="xs" className="shrink-0">
              No baseline
            </Badge>
          ) : null}
        </Flex>

        <Metric className="mt-4 text-2xl font-bold tracking-tight tabular-nums text-slate-50 sm:text-3xl">
          {hasData ? value : '—'}
        </Metric>
      </div>

      {subtitle && (
        <Text className="mt-3 text-xs leading-relaxed text-slate-400">
          {hasData ? subtitle : 'No activity recorded in this range'}
        </Text>
      )}
    </Card>
  );
}

export default memo(MetricCard);
