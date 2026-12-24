import { Suspense, lazy, useState } from 'react';
import { LoadingState } from './components/StatusState';
import { useDashboardData } from './hooks/useDashboardData';
import DashboardLayout from './layouts/DashboardLayout';
import { NAV_ITEMS } from './utils/navigation';

const DashboardPage = lazy(() => import('./pages/DashboardPage'));
const DeveloperActivityPage = lazy(() => import('./pages/DeveloperActivityPage'));
const FocusInterruptionPage = lazy(() => import('./pages/FocusInterruptionPage'));
const SectionPlaceholderPage = lazy(() => import('./pages/SectionPlaceholderPage'));

export default function App() {
  const [activeTab, setActiveTab] = useState('overview');
  const { range, setRange, data, error, loading, isUpdating, refetch } =
    useDashboardData('7d');
  const activeNavItem =
    NAV_ITEMS.find((item) => item.id === activeTab) || NAV_ITEMS[0];

  const renderContent = () => {
    if (activeTab === 'overview') {
      return (
        <DashboardPage
          data={data}
          loading={loading}
          isUpdating={isUpdating}
          error={error}
          onRetry={refetch}
        />
      );
    }

    if (activeTab === 'activity') {
      return (
        <DeveloperActivityPage
          data={data}
          loading={loading}
          isUpdating={isUpdating}
          error={error}
          onRetry={refetch}
        />
      );
    }

    if (
      activeTab === 'flow' ||
      activeTab === 'interruptions' ||
      activeTab === 'switching'
    ) {
      return (
        <FocusInterruptionPage
          data={data}
          loading={loading}
          isUpdating={isUpdating}
          error={error}
          onRetry={refetch}
        />
      );
    }

    return (
      <SectionPlaceholderPage
        sectionId={activeTab}
        title={activeNavItem.label}
        apiEndpoint={data?.apiEndpoint || 'http://localhost:8000/api/v1'}
        connectedToBackend={Boolean(data?.connectedToBackend)}
        backendStatusMessage={data?.backendStatusMessage}
        integrations={data?.activityAnalytics?.integrations || []}
      />
    );
  };

  return (
    <DashboardLayout
      activeTab={activeTab}
      onSelectTab={setActiveTab}
      range={range}
      dateWindowLabel={data?.dateWindowLabel}
      onRangeChange={setRange}
      connectedToBackend={Boolean(data?.connectedToBackend)}
      isSampleData={data?.isSampleData ?? true}
    >
      <Suspense
        fallback={
          <LoadingState
            title={`Loading ${activeNavItem.label}`}
            message="Preparing dashboard view..."
            kpiCount={activeTab === 'overview' ? 4 : 5}
            showSkeleton={
              activeTab === 'overview' ||
              activeTab === 'activity' ||
              activeTab === 'flow' ||
              activeTab === 'interruptions' ||
              activeTab === 'switching'
            }
          />
        }
      >
        {renderContent()}
      </Suspense>
    </DashboardLayout>
  );
}
