export const DATE_RANGE_OPTIONS = [
  { id: '7d', label: 'Last 7 Days', shortLabel: '7D', days: 7 },
  { id: '30d', label: 'Last 30 Days', shortLabel: '30D', days: 30 },
  { id: '90d', label: 'Last 90 Days', shortLabel: '90D', days: 90 },
];

const MONTHS = [
  'Jan',
  'Feb',
  'Mar',
  'Apr',
  'May',
  'Jun',
  'Jul',
  'Aug',
  'Sep',
  'Oct',
  'Nov',
  'Dec',
];

/**
 * Look up metadata for a date range key.
 * @param {string} range
 */
export function getDateRangeMeta(range) {
  return (
    DATE_RANGE_OPTIONS.find((option) => option.id === range) ||
    DATE_RANGE_OPTIONS[0]
  );
}

/**
 * Parse a YYYY-MM-DD or ISO timestamp string into a UTC Date at midnight.
 * @param {string} dateStr
 * @returns {Date}
 */
function parseUtcDate(dateStr) {
  const normalized = dateStr.length === 10 ? `${dateStr}T00:00:00Z` : dateStr;
  return new Date(normalized);
}

/**
 * Format an ISO date string into a readable label (e.g. "Dec 15").
 * @param {string} isoDate
 * @returns {string}
 */
export function formatReadableDate(isoDate) {
  if (!isoDate || typeof isoDate !== 'string') return '—';
  const parsed = parseUtcDate(isoDate);
  if (Number.isNaN(parsed.getTime())) return isoDate;
  return `${MONTHS[parsed.getUTCMonth()]} ${parsed.getUTCDate()}`;
}

/**
 * Format the inclusive date window for a range (e.g. "Dec 9 – Dec 15, 2026").
 * @param {'7d' | '30d' | '90d'} range
 * @param {string} referenceIsoDate
 * @returns {string}
 */
export function formatDateWindow(range, referenceIsoDate) {
  const { days } = getDateRangeMeta(range);
  const end = parseUtcDate(referenceIsoDate);
  if (Number.isNaN(end.getTime())) return '';
  const start = new Date(end.getTime() - (days - 1) * 86400000);
  const startLabel = `${MONTHS[start.getUTCMonth()]} ${start.getUTCDate()}`;
  const endLabel = `${MONTHS[end.getUTCMonth()]} ${end.getUTCDate()}, ${end.getUTCFullYear()}`;
  return `${startLabel} – ${endLabel}`;
}

/**
 * Filter records with an ISO `date` field to the selected day window.
 * @template {{ date: string }} T
 * @param {T[]} records
 * @param {'7d' | '30d' | '90d'} range
 * @param {string} referenceIsoDate
 * @returns {T[]}
 */
export function filterRecordsByDateRange(records, range, referenceIsoDate) {
  if (!Array.isArray(records) || records.length === 0) return [];
  const { days } = getDateRangeMeta(range);
  const end = parseUtcDate(referenceIsoDate);
  if (Number.isNaN(end.getTime())) return [];
  const start = new Date(end.getTime() - (days - 1) * 86400000);

  return records.filter((record) => {
    if (!record?.date) return false;
    const itemDate = parseUtcDate(record.date);
    return !Number.isNaN(itemDate.getTime()) && itemDate >= start && itemDate <= end;
  });
}

/**
 * Get the immediately preceding window of records for valid period-over-period comparisons.
 * Returns an empty array if the dataset does not cover the full prior window.
 * @template {{ date: string }} T
 * @param {T[]} records
 * @param {'7d' | '30d' | '90d'} range
 * @param {string} referenceIsoDate
 * @returns {T[]}
 */
export function getPreviousWindowRecords(records, range, referenceIsoDate) {
  const { days } = getDateRangeMeta(range);
  const currentStart = new Date(
    parseUtcDate(referenceIsoDate).getTime() - (days - 1) * 86400000,
  );
  const prevEnd = new Date(currentStart.getTime() - 86400000);
  const prevStart = new Date(prevEnd.getTime() - (days - 1) * 86400000);

  const matching = records.filter((record) => {
    const itemDate = parseUtcDate(record.date);
    return itemDate >= prevStart && itemDate <= prevEnd;
  });

  return matching.length === days ? matching : [];
}

/**
 * Compute percentage change string when both current and previous values are valid.
 * Returns null if no valid baseline exists.
 * @param {number} current
 * @param {number} previous
 * @param {boolean} lowerIsBetter
 * @returns {{ text: string, deltaType: 'moderateIncrease' | 'moderateDecrease' | 'unchanged' } | null}
 */
export function computeComparisonDelta(current, previous, lowerIsBetter = false) {
  if (!Number.isFinite(previous) || previous < 0 || !Number.isFinite(current)) {
    return null;
  }
  if (previous === 0) {
    return current === 0 ? { text: '0.0%', deltaType: 'unchanged' } : null;
  }
  const pct = ((current - previous) / previous) * 100;
  if (Math.abs(pct) < 0.05) {
    return { text: '0.0%', deltaType: 'unchanged' };
  }
  const sign = pct > 0 ? '+' : '';
  const isPositiveOutcome = lowerIsBetter ? pct < 0 : pct > 0;
  return {
    text: `${sign}${pct.toFixed(1)}%`,
    deltaType: isPositiveOutcome ? 'moderateIncrease' : 'moderateDecrease',
  };
}
