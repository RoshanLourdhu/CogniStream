const STORAGE_KEY = 'cognistream.frontend.settings.v1';
const VALID_RANGES = ['7d', '30d', '90d'];

export const DEFAULT_SETTINGS = {
  defaultRange: '7d',
  deepWorkTargetHours: 4,
  optimalLoadMax: 45,
  moderateLoadMax: 70,
};

/**
 * Validate candidate settings and return field-level errors if invalid.
 * @param {Partial<typeof DEFAULT_SETTINGS>} candidate
 * @returns {{ valid: boolean, errors: Record<string, string>, normalized: typeof DEFAULT_SETTINGS }}
 */
export function validateSettings(candidate) {
  const errors = {};
  const source = candidate && typeof candidate === 'object' ? candidate : {};

  const defaultRange = VALID_RANGES.includes(source.defaultRange)
    ? source.defaultRange
    : DEFAULT_SETTINGS.defaultRange;

  if (source.defaultRange !== undefined && !VALID_RANGES.includes(source.defaultRange)) {
    errors.defaultRange = 'Select 7d, 30d, or 90d.';
  }

  const deepWorkTargetHours = Number(source.deepWorkTargetHours);
  if (
    !Number.isFinite(deepWorkTargetHours) ||
    deepWorkTargetHours < 1 ||
    deepWorkTargetHours > 12
  ) {
    errors.deepWorkTargetHours = 'Daily deep-work target must be between 1 and 12 hours.';
  }

  const optimalLoadMax = Number(source.optimalLoadMax);
  if (!Number.isFinite(optimalLoadMax) || optimalLoadMax < 10 || optimalLoadMax > 75) {
    errors.optimalLoadMax = 'Optimal threshold must be between 10 and 75.';
  }

  const moderateLoadMax = Number(source.moderateLoadMax);
  if (
    !Number.isFinite(moderateLoadMax) ||
    moderateLoadMax < 20 ||
    moderateLoadMax > 95
  ) {
    errors.moderateLoadMax = 'High-load threshold must be between 20 and 95.';
  } else if (Number.isFinite(optimalLoadMax) && moderateLoadMax <= optimalLoadMax + 4) {
    errors.moderateLoadMax =
      'High-load threshold must be at least 5 points above the optimal threshold.';
  }

  const valid = Object.keys(errors).length === 0;
  return {
    valid,
    errors,
    normalized: {
      defaultRange,
      deepWorkTargetHours: Number.isFinite(deepWorkTargetHours)
        ? Math.round(deepWorkTargetHours * 10) / 10
        : DEFAULT_SETTINGS.deepWorkTargetHours,
      optimalLoadMax: Number.isFinite(optimalLoadMax)
        ? Math.round(optimalLoadMax)
        : DEFAULT_SETTINGS.optimalLoadMax,
      moderateLoadMax: Number.isFinite(moderateLoadMax)
        ? Math.round(moderateLoadMax)
        : DEFAULT_SETTINGS.moderateLoadMax,
    },
  };
}

/**
 * Load persisted frontend settings from localStorage, falling back to defaults safely.
 * @returns {typeof DEFAULT_SETTINGS}
 */
export function loadSettings() {
  try {
    if (typeof window === 'undefined' || !window.localStorage) {
      return { ...DEFAULT_SETTINGS };
    }
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return { ...DEFAULT_SETTINGS };
    const parsed = JSON.parse(raw);
    const { valid, normalized } = validateSettings(parsed);
    return valid ? normalized : { ...DEFAULT_SETTINGS };
  } catch {
    return { ...DEFAULT_SETTINGS };
  }
}

/**
 * Persist validated frontend settings to localStorage.
 * @param {typeof DEFAULT_SETTINGS} settings
 * @returns {{ ok: boolean, settings: typeof DEFAULT_SETTINGS, errors: Record<string, string>, storageError?: string }}
 */
export function saveSettings(settings) {
  const { valid, errors, normalized } = validateSettings(settings);
  if (!valid) {
    return { ok: false, settings: normalized, errors };
  }

  try {
    if (typeof window !== 'undefined' && window.localStorage) {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(normalized));
    }
    return { ok: true, settings: normalized, errors: {} };
  } catch {
    return {
      ok: false,
      settings: normalized,
      errors: {},
      storageError: 'Unable to save settings to browser storage.',
    };
  }
}

/**
 * Reset frontend settings to defaults and clear persisted storage.
 * @returns {typeof DEFAULT_SETTINGS}
 */
export function resetSettings() {
  try {
    if (typeof window !== 'undefined' && window.localStorage) {
      window.localStorage.removeItem(STORAGE_KEY);
    }
  } catch {
    // Ignore storage errors in restricted environments
  }
  return { ...DEFAULT_SETTINGS };
}
