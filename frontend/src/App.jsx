import { useState } from 'react';
import { NAV_ITEMS } from './utils/navigation';
import { useDashboardData } from './hooks/useDashboardData';
import DashboardLayout from './layouts/DashboardLayout';
import DashboardPage from './pages/DashboardPage';
import SectionPlaceholderPage from './pages/SectionPlaceholderPage';

export default function App() {
  const [activeTab, setActiveTab] = useState('overview');
  const { range, setRange, data, error, loading, refetch } = useDashboardData('7d');
  const activeNavItem = NAV_ITEMS.find((item) => item.id === activeTab) || NAV_ITEMS[0];

  return (
    <DashboardLayout
      activeTab={activeTab}
      onSelectTab={setActiveTab}
      range={range}
      onRangeChange={setRange}
      connectedToBackend={Boolean(data?.connectedToBackend)}
      isSampleData={data?.isSampleData ?? true}
    >
      {activeTab === 'overview' ? (
        <DashboardPage
          data={data}
          loading={loading}
          error={error}
          onRetry={refetch}
        />
      ) : (
        <SectionPlaceholderPage
          sectionId={activeTab}
          title={activeNavItem.label}
          apiEndpoint={data?.apiEndpoint || 'http://localhost:8000/api/v1'}
          connectedToBackend={Boolean(data?.connectedToBackend)}
          backendStatusMessage={data?.backendStatusMessage}
        />
      )}
    </DashboardLayout>
  );
}
