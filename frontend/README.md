# CogniStream Frontend

React + Vite analytics dashboard for **CogniStream** (*Developer Flow-State & Cognitive Load Analytics*).

> **Sample Data Note:** When backend analytics endpoints are unavailable, the dashboard operates in **Sample Data Mode** with a deterministic 90-day preview dataset and clearly labels all charts and KPIs as `Sample Data`.

## Tech Stack

- **React 18** & **Vite**
- **Tremor (`@tremor/react`)** for KPI cards, charts, tables, and badges
- **Tailwind CSS** for responsive dark-theme layout and styling
- **Lucide React** for icons

## Project Structure

```text
frontend/
├── src/
│   ├── App.jsx                          # Top-level view & date-range state
│   ├── charts/                          # Tremor visualizations & tooltips
│   │   ├── ChartTooltip.jsx
│   │   ├── FlowTrendChart.jsx
│   │   ├── GitHubActivityChart.jsx
│   │   ├── InterruptionSourceChart.jsx
│   │   ├── JiraActivityChart.jsx
│   │   ├── SlackActivityChart.jsx
│   │   └── VsCodeActivityChart.jsx
│   ├── components/                      # Reusable UI building blocks
│   │   ├── ActivityTimeline.jsx
│   │   ├── ChartCard.jsx
│   │   ├── IntegrationStatusCard.jsx
│   │   ├── MetricCard.jsx
│   │   ├── Navbar.jsx
│   │   ├── Sidebar.jsx
│   │   └── StatusState.jsx              # Loading, error, empty & notice states
│   ├── hooks/
│   │   └── useDashboardData.js
│   ├── layouts/
│   │   └── DashboardLayout.jsx
│   ├── pages/
│   │   ├── DashboardPage.jsx
│   │   ├── DeveloperActivityPage.jsx
│   │   └── SectionPlaceholderPage.jsx
│   ├── services/
│   │   ├── api.js
│   │   └── sampleData.js
│   └── utils/
│       ├── activityFilters.js
│       ├── analyticsAdapter.js          # Maps FastAPI analytics responses to UI
│       ├── dateFilters.js               # 7d / 30d / 90d window & delta helpers
│       ├── focusInterruptionAnalytics.js
│       ├── formatters.js
│       ├── navigation.js
│       └── productivityInsights.js
├── package.json
└── vite.config.js
```

## Setup & Scripts

1. Install dependencies:

   ```bash
   cd frontend
   npm ci
   ```

2. Start the development server:

   ```bash
   npm run dev
   ```

3. Build for production:

   ```bash
   npm run build
   ```

4. Run linter:

   ```bash
   npm run lint
   ```

## Environment Variables

- `VITE_API_BASE_URL` (optional, default: `http://localhost:8000/api/v1`) — FastAPI backend base URL used for health probing and analytics integration.

## Backend API Integration

The centralized client in `src/services/api.js` integrates with the CogniStream FastAPI backend (`backend/` on `roshan`) and adapts responses via `src/utils/analyticsAdapter.js`:

- `GET /health` — Backend liveness probe (`checkBackendAvailability`)
- `GET /api/v1/analytics/summary` — `getAnalyticsSummary(filters)`
- `GET /api/v1/analytics/developer/{developer_id}` — `getDeveloperAnalytics(developerId, filters)`
- `GET /api/v1/analytics/focus` — `getFocusAnalytics(filters)`
- `GET /api/v1/analytics/context-switching` — `getContextSwitchingAnalytics(filters)`
- `GET /api/v1/analytics/interruptions` — `getInterruptionAnalytics(filters)`
- `GET /api/v1/analytics/sessions` — `getCodingSessionsAnalytics(filters)`

### Sample Data Mode & Error Handling

- When the FastAPI backend is reachable, `fetchDashboardAnalytics()` queries the live analytics endpoints for the selected date window (`7d`, `30d`, `90d`).
- When the backend is offline or an analytics request fails, the dashboard falls back to the deterministic 90-day preview dataset (`Sample Data Mode`), displays a status banner with a **Retry** button across Overview, Developer Activity, and Focus & Interruption views, and never fabricates unavailable metrics (`null` cognitive load values render as `Pending` rather than `0` or `Unknown`).
