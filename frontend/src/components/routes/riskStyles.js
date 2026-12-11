export const RISK_META = {
  low: {
    label: 'Good Conditions',
    shortLabel: 'Safe',
    color: '#16a34a',
    badgeClass: 'border-emerald-200 bg-emerald-50 text-emerald-800',
  },
  moderate: {
    label: 'Drive with Caution',
    shortLabel: 'Caution',
    color: '#eab308',
    badgeClass: 'border-amber-200 bg-amber-50 text-amber-800',
  },
  high: {
    label: 'High Risk',
    shortLabel: 'High Risk',
    color: '#ea580c',
    badgeClass: 'border-orange-200 bg-orange-50 text-orange-800',
  },
  severe: {
    label: 'Severe Conditions',
    shortLabel: 'Severe',
    color: '#dc2626',
    badgeClass: 'border-red-200 bg-red-50 text-red-800',
  },
  no_travel: {
    label: 'Do Not Travel',
    shortLabel: 'Do Not Travel',
    color: '#7f1d1d',
    badgeClass: 'border-red-300 bg-red-100 text-red-950',
  },
  unavailable: {
    label: 'Weather Data Unavailable',
    shortLabel: 'Unavailable',
    color: '#64748b',
    badgeClass: 'border-slate-200 bg-slate-100 text-slate-700',
  },
}

export function getRiskMeta(level) {
  return RISK_META[level] || RISK_META.unavailable
}
