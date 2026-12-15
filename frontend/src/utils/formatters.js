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
 * Format a decimal hour value into hours and minutes (e.g. 4.5 -> "4.5 hrs").
 * @param {number} hours
 * @returns {string}
 */
export function formatHours(hours) {
  if (!Number.isFinite(hours) || hours < 0) return '0.0 hrs';
  return `${hours.toFixed(1)} hrs`;
}

/**
 * Map a cognitive load score (0-100) to a Tremor badge color and label.
 * @param {number} score
 * @returns {{ label: string, color: 'emerald' | 'amber' | 'rose' }}
 */
export function getCognitiveLoadStatus(score) {
  if (score < 45) return { label: 'Optimal', color: 'emerald' };
  if (score < 70) return { label: 'Moderate', color: 'amber' };
  return { label: 'High Load', color: 'rose' };
}
