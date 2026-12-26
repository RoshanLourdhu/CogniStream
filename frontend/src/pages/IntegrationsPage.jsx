import { memo, useState } from 'react';
import { Badge, Card, Text, Title } from '@tremor/react';
import {
  Database,
  Loader2,
  Plug,
  RefreshCw,
  Server,
  Wifi,
  WifiOff,
} from 'lucide-react';
import IntegrationStatusCard from '../components/IntegrationStatusCard';
import { EmptyState } from '../components/StatusState';
import { checkBackendAvailability } from '../services/api';

const TELEMETRY_COVERAGE = [
  {
    source: 'GitHub',
    availableFields: 'commits, pullRequests, activeRepos',
    pendingFields: 'reviewLatency, prCycleTime',
  },
  {
    source: 'Slack',
    availableFields: 'messages, threads, interruptions',
    pendingFields: 'channelNoiseRatio, responseDelay',
  },
  {
    source: 'Jira',
    availableFields: 'created, completed, updated',
    pendingFields: 'cycleTime, blockerDuration',
  },
  {
    source: 'VS Code ActivityWatch',
    availableFields: 'codingHours, focusedCodingHours, sessions',
    pendingFields: 'interruptedAt, resumedFlowAt',
  },
];

/**
 * Dedicated Integrations & Telemetry Diagnostics page.
 */
function IntegrationsPage({
  apiEndpoint,
  healthEndpoint,
  connectedToBackend = false,
  backendStatusMessage,
  isSampleData = true,
  integrations = [],
  onRefreshDashboard,
}) {
  const [probeState, setProbeState] = useState({
    checking: false,
    result: null,
  });

  const handleRefreshHealth = async () => {
    setProbeState({ checking: true, result: null });
    try {
      const status = await checkBackendAvailability();
      setProbeState({ checking: false, result: status });
      if (onRefreshDashboard) {
        onRefreshDashboard();
      }
    } catch (error) {
      setProbeState({
        checking: false,
        result: {
          reachable: false,
          reason: error?.message || 'Unable to verify backend health.',
        },
      });
    }
  };

  const isReachable = probeState.result
    ? probeState.result.reachable
    : connectedToBackend;
  const statusReason = probeState.result
    ? probeState.result.reason
    : backendStatusMessage;

  return (
    <div className="space-y-6">
      <Card className="rounded-xl border border-slate-800/90 bg-slate-900/90 p-5 ring-slate-800">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-500/15 text-indigo-400 ring-1 ring-indigo-500/25">
              <Plug className="h-4 w-4" aria-hidden="true" />
            </span>
            <div>
              <Title className="text-base font-semibold tracking-tight text-slate-100">
                Telemetry &amp; Backend Integrations
              </Title>
              <Text className="mt-0.5 text-xs text-slate-400">
                Monitor FastAPI health and inspect external tool integration readiness
              </Text>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Badge color={isReachable ? 'emerald' : 'amber'} size="xs">
              <span className="inline-flex items-center gap-1">
                {isReachable ? (
                  <Wifi className="h-3 w-3" aria-hidden="true" />
                ) : (
                  <WifiOff className="h-3 w-3" aria-hidden="true" />
                )}
                <span>{isReachable ? 'Backend Reachable' : 'Backend Offline'}</span>
              </span>
            </Badge>

            <button
              type="button"
              onClick={handleRefreshHealth}
              disabled={probeState.checking}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:bg-slate-800 disabled:opacity-60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
            >
              {probeState.checking ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
              ) : (
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              )}
              <span>{probeState.checking ? 'Checking...' : 'Check Status'}</span>
            </button>
          </div>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3.5 text-xs">
            <div className="flex items-center gap-1.5 font-medium text-slate-300">
              <Server className="h-3.5 w-3.5 text-indigo-400" aria-hidden="true" />
              <span>API Base URL</span>
            </div>
            <p className="mt-1 break-all font-mono text-indigo-300">{apiEndpoint}</p>
            <p className="mt-1.5 text-slate-400">
              Health check: <span className="font-mono text-slate-300">{healthEndpoint}</span>
            </p>
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3.5 text-xs">
            <div className="flex items-center gap-1.5 font-medium text-slate-300">
              <Database className="h-3.5 w-3.5 text-amber-400" aria-hidden="true" />
              <span>Active Data Mode</span>
            </div>
            <p className="mt-1 font-medium text-slate-100">
              {isSampleData ? 'Sample Telemetry Dataset' : 'Live FastAPI Telemetry'}
            </p>
            <p className="mt-1.5 text-slate-400">
              {isReachable
                ? 'FastAPI /health responded OK.'
                : statusReason || 'FastAPI backend is currently unreachable.'}
            </p>
          </div>
        </div>
      </Card>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {integrations.length > 0 ? (
          <IntegrationStatusCard integrations={integrations} />
        ) : (
          <Card className="rounded-xl border border-slate-800/90 bg-slate-900/90 p-5 ring-slate-800">
            <EmptyState
              compact
              title="No Integration Metadata"
              message="Integration status definitions are not available yet."
            />
          </Card>
        )}

        <Card className="rounded-xl border border-slate-800/90 bg-slate-900/90 p-5 ring-slate-800">
          <Title className="text-base font-semibold tracking-tight text-slate-100">
            Telemetry Schema Coverage
          </Title>
          <Text className="mt-1 text-xs text-slate-400">
            Active frontend fields vs. pending backend telemetry fields
          </Text>

          <div className="mt-4 space-y-3">
            {TELEMETRY_COVERAGE.map((row) => (
              <div
                key={row.source}
                className="rounded-xl border border-slate-800/80 bg-slate-950/60 p-3.5 text-xs"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-slate-100">{row.source}</span>
                  <Badge color="slate" size="xs">
                    Schema
                  </Badge>
                </div>
                <p className="mt-2 text-slate-400">
                  Active:{' '}
                  <span className="font-mono text-emerald-300">
                    {row.availableFields}
                  </span>
                </p>
                <p className="mt-1 text-slate-400">
                  Pending:{' '}
                  <span className="font-mono text-amber-300">
                    {row.pendingFields}
                  </span>
                </p>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}

export default memo(IntegrationsPage);
