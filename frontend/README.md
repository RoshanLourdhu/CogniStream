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
│       ├── dateFilters.js               # 7d / 30d / 90d window & delta helpers
│       ├── formatters.js
│       └── navigation.js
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

- `VITE_API_BASE_URL` (optional, default: `http://localhost:8000/api/v1`) — FastAPI backend base URL used for health probing and future analytics integration.
