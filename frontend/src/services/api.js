const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1';

const MOCK_FLOW_TRENDS = {
  '7d': [
    { date: 'Mon', 'Deep Flow (hrs)': 4.2, 'Cognitive Load': 42 },
    { date: 'Tue', 'Deep Flow (hrs)': 3.8, 'Cognitive Load': 58 },
    { date: 'Wed', 'Deep Flow (hrs)': 5.1, 'Cognitive Load': 39 },
    { date: 'Thu', 'Deep Flow (hrs)': 3.1, 'Cognitive Load': 71 },
    { date: 'Fri', 'Deep Flow (hrs)': 4.6, 'Cognitive Load': 47 },
    { date: 'Sat', 'Deep Flow (hrs)': 2.4, 'Cognitive Load': 28 },
    { date: 'Sun', 'Deep Flow (hrs)': 1.9, 'Cognitive Load': 22 },
  ],
  '14d': [
    { date: 'W1 Mon', 'Deep Flow (hrs)': 3.9, 'Cognitive Load': 49 },
    { date: 'W1 Wed', 'Deep Flow (hrs)': 4.4, 'Cognitive Load': 44 },
    { date: 'W1 Fri', 'Deep Flow (hrs)': 4.0, 'Cognitive Load': 52 },
    { date: 'W2 Mon', 'Deep Flow (hrs)': 4.2, 'Cognitive Load': 42 },
    { date: 'W2 Wed', 'Deep Flow (hrs)': 5.1, 'Cognitive Load': 39 },
    { date: 'W2 Fri', 'Deep Flow (hrs)': 4.6, 'Cognitive Load': 47 },
  ],
  '30d': [
    { date: 'Week 1', 'Deep Flow (hrs)': 19.5, 'Cognitive Load': 54 },
    { date: 'Week 2', 'Deep Flow (hrs)': 21.8, 'Cognitive Load': 48 },
    { date: 'Week 3', 'Deep Flow (hrs)': 20.1, 'Cognitive Load': 51 },
    { date: 'Week 4', 'Deep Flow (hrs)': 25.1, 'Cognitive Load': 43 },
  ],
};

const MOCK_INTERRUPTIONS = [
  { source: 'Slack', Count: 18, 'Recovery (min)': 14 },
  { source: 'GitHub PRs', Count: 9, 'Recovery (min)': 19 },
  { source: 'Jira Updates', Count: 7, 'Recovery (min)': 11 },
  { source: 'Meetings', Count: 5, 'Recovery (min)': 24 },
];

const MOCK_SESSIONS = [
  {
    id: 'FS-104',
    workspace: 'cognistream-frontend',
    source: 'VS Code',
    durationMinutes: 115,
    switches: 2,
    cognitiveLoad: 38,
  },
  {
    id: 'FS-103',
    workspace: 'api-ingestion-pipeline',
    source: 'VS Code + GitHub',
    durationMinutes: 82,
    switches: 5,
    cognitiveLoad: 64,
  },
  {
    id: 'FS-102',
    workspace: 'clickhouse-schema',
    source: 'VS Code + Jira',
    durationMinutes: 64,
    switches: 7,
    cognitiveLoad: 74,
  },
  {
    id: 'FS-101',
    workspace: 'dashboard-components',
    source: 'VS Code',
    durationMinutes: 130,
    switches: 1,
    cognitiveLoad: 34,
  },
];

/**
 * Fetch dashboard analytics for a given range.
 * Uses local mock data for Day 1 until FastAPI endpoints are connected.
 * @param {'7d' | '14d' | '30d'} range
 */
export async function fetchDashboardAnalytics(range = '7d') {
  const kpisByRange = {
    '7d': {
      deepFlowMinutes: 251,
      deepFlowDelta: '+12.4%',
      cognitiveLoadScore: 44,
      cognitiveLoadDelta: '-6.2%',
      interruptionsPerDay: 5.6,
      interruptionsDelta: '-8.1%',
      contextSwitchCostMin: 16,
      contextSwitchDelta: '-4.0%',
    },
    '14d': {
      deepFlowMinutes: 238,
      deepFlowDelta: '+8.1%',
      cognitiveLoadScore: 47,
      cognitiveLoadDelta: '-3.5%',
      interruptionsPerDay: 6.1,
      interruptionsDelta: '-5.0%',
      contextSwitchCostMin: 18,
      contextSwitchDelta: '-2.2%',
    },
    '30d': {
      deepFlowMinutes: 229,
      deepFlowDelta: '+15.0%',
      cognitiveLoadScore: 49,
      cognitiveLoadDelta: '-7.8%',
      interruptionsPerDay: 6.4,
      interruptionsDelta: '-9.3%',
      contextSwitchCostMin: 19,
      contextSwitchDelta: '-6.5%',
    },
  };

  return {
    apiEndpoint: API_BASE_URL,
    connectedToBackend: false,
    kpis: kpisByRange[range] || kpisByRange['7d'],
    flowTrends: MOCK_FLOW_TRENDS[range] || MOCK_FLOW_TRENDS['7d'],
    interruptions: MOCK_INTERRUPTIONS,
    recentSessions: MOCK_SESSIONS,
  };
}
