import { Badge, Card, Text, Title } from '@tremor/react';

const SECTION_DESCRIPTIONS = {
  flow: 'Detailed timeline of uninterrupted deep-work blocks and IDE activity windows.',
  interruptions: 'Granular log of Slack, GitHub PR, and meeting interruptions with recovery costs.',
  switching: 'Cross-repository and ticket context-switching frequency and cognitive overhead.',
  integrations: 'Connection status for GitHub, Slack, Jira, VS Code ActivityWatch, and FastAPI.',
  settings: 'Configure focus thresholds, alert sensitivity, and backend API endpoints.',
};

/**
 * Clean placeholder view for secondary navigation sections during Day 1 setup.
 */
export default function SectionPlaceholderPage({ sectionId, title, apiEndpoint }) {
  return (
    <Card className="bg-slate-900/90 ring-slate-800 border border-slate-800/80">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Title className="text-slate-100">{title}</Title>
        <Badge color="indigo" size="xs">
          Ready for FastAPI Integration
        </Badge>
      </div>
      <Text className="mt-2 text-slate-400">
        {SECTION_DESCRIPTIONS[sectionId] || 'Module scaffolded for upcoming sprint features.'}
      </Text>
      <div className="mt-4 rounded-lg border border-slate-800 bg-slate-950/70 p-3 text-xs text-slate-400">
        Configured API base URL: <span className="font-mono text-indigo-300">{apiEndpoint}</span>
      </div>
    </Card>
  );
}
