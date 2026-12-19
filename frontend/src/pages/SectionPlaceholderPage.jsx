import { Badge, Card, Text, Title } from '@tremor/react';
import { Plug, WifiOff } from 'lucide-react';
import IntegrationStatusCard from '../components/IntegrationStatusCard';

const SECTION_DESCRIPTIONS = {
  flow: 'Detailed timeline of uninterrupted deep-work blocks and IDE activity windows.',
  interruptions: 'Granular log of Slack, GitHub PR, and meeting interruptions with recovery costs.',
  switching: 'Cross-repository and ticket context-switching frequency and cognitive overhead.',
  integrations: 'Connection status for GitHub, Slack, Jira, VS Code ActivityWatch, and FastAPI.',
  settings: 'Configure focus thresholds, alert sensitivity, and backend API endpoints.',
};

/**
 * Consistent secondary view for navigation sections awaiting dedicated backend endpoints.
 */
export default function SectionPlaceholderPage({
  sectionId,
  title,
  apiEndpoint,
  connectedToBackend = false,
  backendStatusMessage,
  integrations = [],
}) {
  const StatusIcon = connectedToBackend ? Plug : WifiOff;

  return (
    <div className="space-y-6">
      <Card className="rounded-xl border border-slate-800/90 bg-slate-900/90 p-5 ring-slate-800">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <span className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-slate-800 text-slate-300 ring-1 ring-slate-700">
              <StatusIcon className="h-4 w-4" aria-hidden="true" />
            </span>
            <Title className="text-base font-semibold tracking-tight text-slate-100">
              {title}
            </Title>
          </div>
          <Badge color={connectedToBackend ? 'indigo' : 'amber'} size="xs">
            {connectedToBackend ? 'Ready for FastAPI Integration' : 'Integration Unavailable'}
          </Badge>
        </div>

        <Text className="mt-3 text-xs leading-relaxed text-slate-400">
          {SECTION_DESCRIPTIONS[sectionId] || 'Module scaffolded for upcoming sprint features.'}
        </Text>

        <div className="mt-4 space-y-1.5 rounded-xl border border-slate-800 bg-slate-950/70 p-3.5 text-xs text-slate-400">
          <div>
            Configured API base URL:{' '}
            <span className="font-mono text-indigo-300">{apiEndpoint}</span>
          </div>
          {!connectedToBackend && (
            <div className="text-amber-300/90">
              Status: {backendStatusMessage || 'Backend service unavailable.'}
            </div>
          )}
        </div>
      </Card>

      {sectionId === 'integrations' && integrations.length > 0 && (
        <IntegrationStatusCard integrations={integrations} />
      )}
    </div>
  );
}
