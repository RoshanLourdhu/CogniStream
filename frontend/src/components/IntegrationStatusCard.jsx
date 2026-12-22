import { memo } from 'react';
import { Badge, Card, Text, Title } from '@tremor/react';
import {
  AlertCircle,
  CheckCircle2,
  Code2,
  Database,
  GitBranch,
  KanbanSquare,
  MessageSquare,
  Unplug,
} from 'lucide-react';
import { EmptyState } from './StatusState';

const TOOL_ICONS = {
  github: GitBranch,
  slack: MessageSquare,
  jira: KanbanSquare,
  vscode: Code2,
};

const STATUS_META = {
  connected: {
    label: 'Connected',
    color: 'emerald',
    icon: CheckCircle2,
  },
  disconnected: {
    label: 'Disconnected',
    color: 'slate',
    icon: Unplug,
  },
  unavailable: {
    label: 'Unavailable',
    color: 'rose',
    icon: AlertCircle,
  },
  sample: {
    label: 'Sample Data',
    color: 'amber',
    icon: Database,
  },
};

/**
 * Integration status overview for GitHub, Slack, Jira, and VS Code.
 * Clearly distinguishes Connected, Disconnected, Unavailable, and Sample Data.
 */
function IntegrationStatusCard({ integrations = [] }) {
  return (
    <Card className="border border-slate-800/90 bg-slate-900/90 p-5 ring-slate-800">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <Title className="text-base font-semibold text-slate-100">
            Integration Status
          </Title>
          <Text className="mt-1 text-xs text-slate-400">
            Telemetry source connectivity (live endpoints not yet verified)
          </Text>
        </div>
        <Badge color="amber" size="xs">
          Preview Mode
        </Badge>
      </div>

      {integrations.length === 0 ? (
        <div className="mt-4">
          <EmptyState
            compact
            title="No Integrations Configured"
            message="No telemetry integrations are registered yet."
          />
        </div>
      ) : (
        <div className="mt-5 space-y-3">
          {integrations.map((item) => {
            const ToolIcon = TOOL_ICONS[item.id] || Code2;
            const statusCfg = STATUS_META[item.status] || STATUS_META.unavailable;
            const StatusIcon = statusCfg.icon;

            return (
              <div
                key={item.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-800/80 bg-slate-950/60 p-3.5"
              >
                <div className="flex items-center gap-3">
                  <span className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-slate-800/80 text-slate-200 ring-1 ring-slate-700">
                    <ToolIcon className="h-4 w-4" aria-hidden="true" />
                  </span>
                  <div>
                    <p className="text-sm font-medium text-slate-100">
                      {item.name}
                    </p>
                    <p className="text-xs text-slate-400">{item.description}</p>
                  </div>
                </div>

                <Badge color={statusCfg.color} size="xs">
                  <span className="inline-flex items-center gap-1">
                    <StatusIcon className="h-3 w-3" aria-hidden="true" />
                    <span>{statusCfg.label}</span>
                  </span>
                </Badge>
              </div>
            );
          })}
        </div>
      )}
    </Card>
  );
}

export default memo(IntegrationStatusCard);
