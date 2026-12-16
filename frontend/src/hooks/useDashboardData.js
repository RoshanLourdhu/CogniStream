import { useEffect, useState } from 'react';
import { fetchDashboardAnalytics } from '../services/api';

/**
 * Manage dashboard analytics state and selected time window.
 */
export function useDashboardData(initialRange = '7d') {
  const [range, setRange] = useState(initialRange);
  const [state, setState] = useState({ loadedRange: null, data: null });

  useEffect(() => {
    let active = true;

    fetchDashboardAnalytics(range).then((result) => {
      if (active) {
        setState({ loadedRange: range, data: result });
      }
    });

    return () => {
      active = false;
    };
  }, [range]);

  const loading = state.loadedRange !== range;

  return { range, setRange, data: state.data, loading };
}
