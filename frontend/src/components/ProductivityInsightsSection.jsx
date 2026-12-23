import { memo, useMemo } from 'react';
import { Badge, Card, Text, Title } from '@tremor/react';
import {
  Award,
  BellOff,
  Clock,
  Gauge,
  PieChart,
  Sparkles,
} from 'lucide-react';
import { deriveProductivityInsights } from '../utils/productivityInsights';
import { EmptyState } from './StatusState';

const INSIGHT_STYLE = {
  'most-active-tool': {
    icon: Award,
    accent: 'bg-indigo-500/15 text-indigo-400 ring-indigo-500/25',
  },
  'activity-distribution': {
    icon: PieChart,
    accent: 'bg-cyan-500/15 text-cyan-400 ring-cyan-500/25',
  },
  'focus-observation': {
    icon: Clock,
    accent: 'bg-emerald-500/15 text-emerald-400 ring-emerald-500/25',
  },
  'interruption-pattern': {
    icon: BellOff,
    accent: 'bg-rose-500/15 text-rose-400 ring-rose-500/25',
  },
  'metric-summary': {
    icon: Gauge,
    accent: 'bg-amber-500/15 text-amber-400 ring-amber-500/25',
  },
};

/**
 * Reusable productivity insights section derived from active dashboard analytics.
 */
function ProductivityInsightsSection({
  data,
  selectedSources = [],
  rangeLabel = 'Last 7 Days',
}) {
  const { hasInsights, insights } = useMemo(
    () => deriveProductivityInsights(data, { selectedSources }),
    [data, selectedSources],
  );

  return (
    <Card className="rounded-xl border border-slate-800/90 bg-slate-900/90 p-5 ring-slate-800">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-500/15 text-indigo-400 ring-1 ring-indigo-500/25">
            <Sparkles className="h-4 w-4" aria-hidden="true" />
          </span>
          <div>
            <Title className="text-base font-semibold tracking-tight text-slate-100">
              Productivity Insights
            </Title>
            <Text className="mt-0.5 text-xs text-slate-400">
              Data-driven observations derived from {rangeLabel} telemetry
            </Text>
          </div>
        </div>
        <Badge color="indigo" size="xs">
          {hasInsights ? `${insights.length} insights` : 'No data'}
        </Badge>
      </div>

      {!hasInsights ? (
        <div className="mt-4">
          <EmptyState
            compact
            title="Insufficient Data for Insights"
            message={`Not enough telemetry was recorded in ${rangeLabel} to generate reliable productivity insights.`}
          />
        </div>
      ) : (
        <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {insights.map((item) => {
            const style = INSIGHT_STYLE[item.id] || INSIGHT_STYLE['metric-summary'];
            const Icon = style.icon;
            return (
              <div
                key={item.id}
                className="flex flex-col justify-between rounded-xl border border-slate-800/80 bg-slate-950/60 p-4"
              >
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <span className="flex items-center gap-2 text-xs font-medium text-slate-300">
                      <span
                        className={`inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-lg ring-1 ${style.accent}`}
                      >
                        <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                      </span>
                      <span>{item.title}</span>
                    </span>
                    <Badge color={item.tone} size="xs" className="shrink-0">
                      {item.category}
                    </Badge>
                  </div>

                  <p className="mt-3 text-base font-semibold tracking-tight tabular-nums text-slate-100">
                    {item.metric}
                  </p>
                </div>

                <p className="mt-1.5 text-xs leading-relaxed text-slate-400">
                  {item.detail}
                </p>
              </div>
            );
          })}
        </div>
      )}
    </Card>
  );
}

export default memo(ProductivityInsightsSection);
