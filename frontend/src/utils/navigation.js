import {
  Activity,
  BellOff,
  GitBranch,
  Layers,
  LayoutDashboard,
  Plug,
  Settings,
} from 'lucide-react';

export const NAV_ITEMS = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'activity', label: 'Developer Activity', icon: Layers },
  { id: 'flow', label: 'Flow Sessions', icon: Activity },
  { id: 'interruptions', label: 'Interruptions', icon: BellOff },
  { id: 'switching', label: 'Context Switching', icon: GitBranch },
  { id: 'integrations', label: 'Integrations', icon: Plug },
  { id: 'settings', label: 'Settings', icon: Settings },
];
