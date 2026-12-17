/**
 * Format a duration in minutes to a concise human-readable string (e.g. "4h 20m").
 * @param {number} minutes
 * @returns {string}
 */
export function formatMinutes(minutes) {
  if (!Number.isFinite(minutes) || minutes < 0) return '0m';
  const hrs = Math.floor(minutes / 60);
  const mins = Math.round(minutes % 60);
  if (hrs === 0) return `${mins}m`;
  return mins === 0 ? `${hrs}h` : `${hrs}h ${mins}m`;
}

/**
 * Format a decimal hour value into hours (e.g. 4 -> "4.0 hrs").
 * @param {number} hours
 * @returns {string}
 */
export function formatHours(hours) {
  if (!Number.isFinite(hours) || hours < 0) return '0.0 hrs';
  return `${hours.toFixed(1)} hrs`;
}

/**
 * Format integer counts with locale grouping (e.g. 1240 -> "1,240").
 * @param {number} value
 * @returns {string}
 */
export function formatCount(value) {
  if (!Number.isFinite(value) || value < 0) return '0';
  return Math.round(value).toLocaleString('en-US');
}

/**
 * Format a daily rate (e.g. 5.6 -> "5.6 / day").
 * @param {number} value
 * @param {string} [unit]
 * @returns {string}
 */
export function formatRate(value, unit = 'day') {
  if (!Number.isFinite(value) || value < 0) return `0.0 / ${unit}`;
  return `${value.toFixed(1)} / ${unit}`;
}

/**
 * Map a cognitive load score (0-100) to a Tremor badge color and label.
 * @param {number} score
 * @returns {{ label: string, color: 'emerald' | 'amber' | 'rose' }}
 */
export function getCognitiveLoadStatus(score) {
  if (!Number.isFinite(score)) return { label: 'Unknown', color: 'amber' };
  if (score < 45) return { label: 'Optimal', color: 'emerald' };
  if (score < 70) return { label: 'Moderate', color: 'amber' };
  return { label: 'High Load', color: 'rose' };
}
