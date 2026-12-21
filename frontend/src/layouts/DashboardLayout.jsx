import { useState } from 'react';
import Navbar from '../components/Navbar';
import Sidebar from '../components/Sidebar';
import { NAV_ITEMS } from '../utils/navigation';

/**
 * Main responsive shell layout for the CogniStream analytics dashboard.
 */
export default function DashboardLayout({
  activeTab,
  onSelectTab,
  range,
  dateWindowLabel,
  onRangeChange,
  connectedToBackend,
  isSampleData = true,
  children,
}) {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const activeItem = NAV_ITEMS.find((item) => item.id === activeTab) || NAV_ITEMS[0];

  return (
    <div className="flex min-h-screen bg-slate-950 text-slate-100">
      <Sidebar
        activeTab={activeTab}
        onSelectTab={onSelectTab}
        open={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <Navbar
          activeTabLabel={activeItem.label}
          range={range}
          dateWindowLabel={dateWindowLabel}
          onRangeChange={onRangeChange}
          onToggleSidebar={() => setSidebarOpen((prev) => !prev)}
          connectedToBackend={connectedToBackend}
          isSampleData={isSampleData}
        />

        <main className="flex-1 p-4 sm:p-6">
          <div className="mx-auto max-w-7xl space-y-6">{children}</div>
        </main>
      </div>
    </div>
  );
}
