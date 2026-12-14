import { useEffect, useState } from 'react';
import { fetchDashboardAnalytics } from '../services/api';

/**
 * Manage dashboard analytics state and selected time window.
 */
export function useDashboardData(initialRange = '7d') {
  const [range, setRange] = useState(initialRange);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    setLoading(true);

    fetchDashboardAnalytics(range).then((result) => {
      if (active) {
        setData(result);
        setLoading(false);
      }
    });

    return () => {
      active = false;
    };
  }, [range]);

  return { range, setRange, data, loading };
}
