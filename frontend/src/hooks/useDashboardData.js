import { useCallback, useEffect, useState } from 'react';
import { fetchDashboardAnalytics } from '../services/api';

/**
 * Manage dashboard analytics state, selected date window, error handling, and retries.
 * Distinguishes initial loading from background range updates to prevent layout flash.
 */
export function useDashboardData(initialRange = '7d') {
  const [range, setRange] = useState(initialRange);
  const [reloadToken, setReloadToken] = useState(0);
  const [state, setState] = useState({
    loadedKey: null,
    data: null,
    error: null,
  });

  const requestKey = `${range}:${reloadToken}`;

  useEffect(() => {
    const controller = new AbortController();
    let active = true;

    fetchDashboardAnalytics(range, { signal: controller.signal })
      .then((result) => {
        if (active) {
          setState({
            loadedKey: requestKey,
            data: result,
            error: null,
          });
        }
      })
      .catch((err) => {
        if (err?.name === 'AbortError') return;
        if (active) {
          setState((prev) => ({
            loadedKey: requestKey,
            data: prev.data,
            error:
              err?.message ||
              'Failed to load analytics data. Please try again.',
          }));
        }
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, [range, requestKey]);

  const refetch = useCallback(() => {
    setReloadToken((prev) => prev + 1);
  }, []);

  const isPending = state.loadedKey !== requestKey;
  const loading = isPending && !state.data;
  const isUpdating = isPending && Boolean(state.data);

  return {
    range,
    setRange,
    data: state.data,
    error: isPending ? null : state.error,
    loading,
    isUpdating,
    refetch,
  };
}
