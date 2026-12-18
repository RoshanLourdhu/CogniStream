import { Badge, Card, Text, Title } from '@tremor/react';
import {
  Clock,
  Code2,
  GitBranch,
  KanbanSquare,
  MessageSquare,
} from 'lucide-react';
import { formatReadableDate } from '../utils/dateFilters';
import { EmptyState } from './StatusState';

const SOURCE_CONFIG = {
  GitHub: {
    icon: GitBranch,
    accent: 'bg-indigo-500/15 text-indigo-400 ring-indigo-500/30',
    badgeColor: 'indigo',
  },
  Slack: {
    icon: MessageSquare,
    accent: 'bg-sky-500/15 text-sky-400 ring-sky-500/30',
    badgeColor: 'sky',
  },
  Jira: {
    icon: KanbanSquare,
    accent: 'bg-amber-500/15 text-amber-400 ring-amber-500/30',
    badgeColor: 'amber',
  },
  'VS Code': {
    icon: Code2,
    accent: 'bg-emerald-500/15 text-emerald-400 ring-emerald-500/30',
    badgeColor: 'emerald',
  },
};

/**
 * Chronological developer activity timeline across tools.
 */
export default function ActivityTimeline({
  events = [],
  rangeLabel = 'Last 7 Days',
}) {
  return (
    <Card className="border border-slate-800/90 bg-slate-900/90 p-5 ring-slate-800">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <Title className="text-base font-semibold text-slate-100">
            Activity Timeline
          </Title>
          <Text className="mt-1 text-xs text-slate-400">
            Chronological developer events across tracked tools · {rangeLabel}
          </Text>
        </div>
        <Badge color="slate" size="xs">
          {events.length} events
        </Badge>
      </div>

      {events.length === 0 ? (
        <div className="mt-4">
          <EmptyState
            compact
            title="No Timeline Events"
            message={`No chronological activity events were recorded for ${rangeLabel}.`}
          />
        </div>
      ) : (
        <ol className="mt-5 space-y-4">
          {events.map((event) => {
            const cfg = SOURCE_CONFIG[event.source] || SOURCE_CONFIG['VS Code'];
            const Icon = cfg.icon;
            return (
              <li
                key={event.id}
                className="flex items-start gap-3 rounded-xl border border-slate-800/80 bg-slate-950/60 p-3.5"
              >
                <span
                  className={`mt-0.5 inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ring-1 ${cfg.accent}`}
                >
                  <Icon className="h-4 w-4" aria-hidden="true" />
                </span>

                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-medium text-slate-100">
                        {event.source}
                      </span>
                      <Badge color={cfg.badgeColor} size="xs">
                        {event.category}
                      </Badge>
                    </div>
                    <span className="inline-flex items-center gap-1 text-xs text-slate-400">
                      <Clock className="h-3 w-3" aria-hidden="true" />
                      <span>
                        {formatReadableDate(event.date)} · {event.time}
                      </span>
                    </span>
                  </div>
                  <p className="mt-1.5 text-xs leading-relaxed text-slate-300">
                    {event.description}
                  </p>
                </div>
              </li>
            );
          })}
        </ol>
      )}
    </Card>
  );
}
