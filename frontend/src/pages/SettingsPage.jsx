import { memo, useState } from 'react';
import { Badge, Card, Text, Title } from '@tremor/react';
import {
  AlertCircle,
  CheckCircle2,
  Loader2,
  RotateCcw,
  Save,
  Server,
  Settings,
  Sliders,
  Wifi,
  WifiOff,
} from 'lucide-react';
import { checkBackendAvailability } from '../services/api';
import { DATE_RANGE_OPTIONS } from '../utils/dateFilters';
import {
  DEFAULT_SETTINGS,
  loadSettings,
  resetSettings,
  saveSettings,
} from '../utils/settingsStorage';

/**
 * Interactive Settings & Preferences page for dashboard defaults, thresholds, and API health checks.
 */
function SettingsPage({
  apiEndpoint,
  healthEndpoint,
  connectedToBackend = false,
  onApplyDefaultRange,
}) {
  const [formState, setFormState] = useState(() => loadSettings());
  const [fieldErrors, setFieldErrors] = useState({});
  const [feedback, setFeedback] = useState(null);
  const [healthTest, setHealthTest] = useState({
    testing: false,
    result: null,
  });

  const handleFieldChange = (field, value) => {
    setFormState((prev) => ({ ...prev, [field]: value }));
    setFieldErrors((prev) => {
      if (!prev[field]) return prev;
      const next = { ...prev };
      delete next[field];
      return next;
    });
    setFeedback(null);
  };

  const handleSave = (event) => {
    event.preventDefault();
    const result = saveSettings(formState);

    if (!result.ok) {
      setFieldErrors(result.errors || {});
      setFeedback({
        type: 'error',
        message:
          result.storageError ||
          'Please fix the highlighted validation errors before saving.',
      });
      return;
    }

    setFormState(result.settings);
    setFieldErrors({});
    setFeedback({
      type: 'success',
      message: 'Preferences saved locally and applied.',
    });
    if (onApplyDefaultRange) {
      onApplyDefaultRange(result.settings.defaultRange);
    }
  };

  const handleReset = () => {
    const defaults = resetSettings();
    setFormState(defaults);
    setFieldErrors({});
    setFeedback({
      type: 'success',
      message: 'Preferences reset to CogniStream defaults.',
    });
    if (onApplyDefaultRange) {
      onApplyDefaultRange(defaults.defaultRange);
    }
  };

  const handleTestConnection = async () => {
    setHealthTest({ testing: true, result: null });
    try {
      const status = await checkBackendAvailability();
      setHealthTest({ testing: false, result: status });
    } catch (error) {
      setHealthTest({
        testing: false,
        result: {
          reachable: false,
          reason: error?.message || 'Unable to complete health check.',
        },
      });
    }
  };

  const isReachable = healthTest.result
    ? healthTest.result.reachable
    : connectedToBackend;

  return (
    <form onSubmit={handleSave} className="space-y-6" noValidate>
      <Card className="rounded-xl border border-slate-800/90 bg-slate-900/90 p-5 ring-slate-800">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-500/15 text-indigo-400 ring-1 ring-indigo-500/25">
              <Settings className="h-4 w-4" aria-hidden="true" />
            </span>
            <div>
              <Title className="text-base font-semibold tracking-tight text-slate-100">
                Dashboard Preferences
              </Title>
              <Text className="mt-0.5 text-xs text-slate-400">
                Configure default date windows, focus goals, and cognitive load thresholds
              </Text>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={handleReset}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs font-medium text-slate-300 transition hover:bg-slate-800 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Reset Defaults</span>
            </button>
            <button
              type="submit"
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-medium text-white shadow-sm transition hover:bg-indigo-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-400"
            >
              <Save className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Save Settings</span>
            </button>
          </div>
        </div>

        {feedback && (
          <div
            role={feedback.type === 'error' ? 'alert' : 'status'}
            className={`mt-4 flex items-center gap-2 rounded-xl border px-3.5 py-2.5 text-xs ${
              feedback.type === 'error'
                ? 'border-rose-500/30 bg-rose-500/10 text-rose-200'
                : 'border-emerald-500/30 bg-emerald-500/10 text-emerald-200'
            }`}
          >
            {feedback.type === 'error' ? (
              <AlertCircle className="h-4 w-4 shrink-0 text-rose-400" aria-hidden="true" />
            ) : (
              <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" aria-hidden="true" />
            )}
            <span>{feedback.message}</span>
          </div>
        )}
      </Card>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card className="rounded-xl border border-slate-800/90 bg-slate-900/90 p-5 ring-slate-800">
          <div className="flex items-center gap-2.5">
            <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-emerald-500/15 text-emerald-400 ring-1 ring-emerald-500/25">
              <Sliders className="h-4 w-4" aria-hidden="true" />
            </span>
            <div>
              <Title className="text-base font-semibold tracking-tight text-slate-100">
                Focus &amp; Thresholds
              </Title>
              <Text className="mt-0.5 text-xs text-slate-400">
                Local display defaults persisted in browser storage
              </Text>
            </div>
          </div>

          <div className="mt-5 space-y-4">
            <div>
              <label
                htmlFor="default-range-select"
                className="block text-xs font-medium text-slate-300"
              >
                Default Date Range
              </label>
              <select
                id="default-range-select"
                value={formState.defaultRange}
                onChange={(e) => handleFieldChange('defaultRange', e.target.value)}
                className="mt-1.5 w-full rounded-lg border border-slate-800 bg-slate-950 px-3 py-2 text-xs text-slate-100 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
              >
                {DATE_RANGE_OPTIONS.map((option) => (
                  <option key={option.id} value={option.id}>
                    {option.label}
                  </option>
                ))}
              </select>
              {fieldErrors.defaultRange && (
                <p className="mt-1 text-xs text-rose-400">{fieldErrors.defaultRange}</p>
              )}
            </div>

            <div>
              <label
                htmlFor="deep-work-target"
                className="block text-xs font-medium text-slate-300"
              >
                Daily Deep-Work Target (hours)
              </label>
              <input
                id="deep-work-target"
                type="number"
                min={1}
                max={12}
                step={0.5}
                value={formState.deepWorkTargetHours}
                onChange={(e) =>
                  handleFieldChange('deepWorkTargetHours', e.target.value)
                }
                className="mt-1.5 w-full rounded-lg border border-slate-800 bg-slate-950 px-3 py-2 text-xs tabular-nums text-slate-100 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
              />
              {fieldErrors.deepWorkTargetHours && (
                <p className="mt-1 text-xs text-rose-400">
                  {fieldErrors.deepWorkTargetHours}
                </p>
              )}
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label
                  htmlFor="optimal-load-max"
                  className="block text-xs font-medium text-slate-300"
                >
                  Optimal Load Max (10–75)
                </label>
                <input
                  id="optimal-load-max"
                  type="number"
                  min={10}
                  max={75}
                  value={formState.optimalLoadMax}
                  onChange={(e) =>
                    handleFieldChange('optimalLoadMax', e.target.value)
                  }
                  className="mt-1.5 w-full rounded-lg border border-slate-800 bg-slate-950 px-3 py-2 text-xs tabular-nums text-slate-100 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
                />
                {fieldErrors.optimalLoadMax && (
                  <p className="mt-1 text-xs text-rose-400">
                    {fieldErrors.optimalLoadMax}
                  </p>
                )}
              </div>

              <div>
                <label
                  htmlFor="moderate-load-max"
                  className="block text-xs font-medium text-slate-300"
                >
                  High-Load Threshold (20–95)
                </label>
                <input
                  id="moderate-load-max"
                  type="number"
                  min={20}
                  max={95}
                  value={formState.moderateLoadMax}
                  onChange={(e) =>
                    handleFieldChange('moderateLoadMax', e.target.value)
                  }
                  className="mt-1.5 w-full rounded-lg border border-slate-800 bg-slate-950 px-3 py-2 text-xs tabular-nums text-slate-100 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
                />
                {fieldErrors.moderateLoadMax && (
                  <p className="mt-1 text-xs text-rose-400">
                    {fieldErrors.moderateLoadMax}
                  </p>
                )}
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2 pt-1 text-xs">
              <Badge color="emerald" size="xs">
                Optimal &lt; {formState.optimalLoadMax || DEFAULT_SETTINGS.optimalLoadMax}
              </Badge>
              <Badge color="amber" size="xs">
                Moderate {formState.optimalLoadMax || DEFAULT_SETTINGS.optimalLoadMax}–
                {(Number(formState.moderateLoadMax) || DEFAULT_SETTINGS.moderateLoadMax) - 1}
              </Badge>
              <Badge color="rose" size="xs">
                High Load ≥ {formState.moderateLoadMax || DEFAULT_SETTINGS.moderateLoadMax}
              </Badge>
            </div>
          </div>
        </Card>

        <Card className="rounded-xl border border-slate-800/90 bg-slate-900/90 p-5 ring-slate-800">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-cyan-500/15 text-cyan-400 ring-1 ring-cyan-500/25">
                <Server className="h-4 w-4" aria-hidden="true" />
              </span>
              <div>
                <Title className="text-base font-semibold tracking-tight text-slate-100">
                  Backend API Connection
                </Title>
                <Text className="mt-0.5 text-xs text-slate-400">
                  Configured via VITE_API_BASE_URL environment variable
                </Text>
              </div>
            </div>

            <Badge color={isReachable ? 'emerald' : 'amber'} size="xs">
              <span className="inline-flex items-center gap-1">
                {isReachable ? (
                  <Wifi className="h-3 w-3" aria-hidden="true" />
                ) : (
                  <WifiOff className="h-3 w-3" aria-hidden="true" />
                )}
                <span>{isReachable ? 'Reachable' : 'Unreachable'}</span>
              </span>
            </Badge>
          </div>

          <div className="mt-5 space-y-3 rounded-xl border border-slate-800 bg-slate-950/70 p-4 text-xs text-slate-300">
            <div>
              <span className="text-slate-400">API Base URL:</span>
              <p className="mt-0.5 break-all font-mono text-indigo-300">
                {apiEndpoint}
              </p>
            </div>
            <div>
              <span className="text-slate-400">Health Endpoint:</span>
              <p className="mt-0.5 break-all font-mono text-slate-200">
                {healthEndpoint}
              </p>
            </div>
            {healthTest.result && (
              <p
                className={
                  healthTest.result.reachable ? 'text-emerald-300' : 'text-amber-300'
                }
              >
                {healthTest.result.reachable
                  ? 'Health check succeeded: FastAPI backend responded OK.'
                  : `Health check failed: ${healthTest.result.reason}`}
              </p>
            )}
          </div>

          <div className="mt-4">
            <button
              type="button"
              onClick={handleTestConnection}
              disabled={healthTest.testing}
              className="inline-flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2 text-xs font-medium text-slate-200 transition hover:bg-slate-800 disabled:opacity-60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
            >
              {healthTest.testing ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
              ) : (
                <Server className="h-3.5 w-3.5" aria-hidden="true" />
              )}
              <span>
                {healthTest.testing ? 'Testing Connection...' : 'Test Connection'}
              </span>
            </button>
          </div>
        </Card>
      </div>
    </form>
  );
}

export default memo(SettingsPage);
