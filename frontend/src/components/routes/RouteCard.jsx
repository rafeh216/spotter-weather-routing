import { Check, Clock, Milestone } from 'lucide-react'
import { getRiskMeta } from './riskStyles'
import { getRouteColor } from './routeColors'

export default function RouteCard({
  route,
  index,
  isSelected,
  isRecommended,
  onSelect,
}) {
  const color = getRouteColor(index)
  const summary = route.risk_summary
  const conditionMeta = summary ? getRiskMeta(summary.highest_risk_level) : null

  return (
    <button
      type="button"
      onClick={() => onSelect(route.id)}
      className={`w-full rounded-lg border p-3.5 text-left transition ${
        isSelected
          ? 'border-[#0f4c81] bg-sky-50/50 ring-1 ring-[#0f4c81]'
          : 'border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50'
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span
            className="h-3 w-3 shrink-0 rounded-full"
            style={{ backgroundColor: color }}
          />
          <span className="text-sm font-semibold text-slate-900">
            {route.name}
          </span>
          {isRecommended && (
            <span className="inline-flex items-center gap-1 rounded border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-800">
              <Check className="h-3 w-3" />
              Best Route
            </span>
          )}
        </div>

        {conditionMeta && (
          <span
            className={`rounded border px-2 py-0.5 text-[11px] font-medium ${conditionMeta.badgeClass}`}
          >
            {conditionMeta.label}
          </span>
        )}
      </div>

      <div className="mt-2.5 flex items-center gap-4 text-xs text-slate-700">
        <span className="inline-flex items-center gap-1 font-medium">
          <Milestone className="h-3.5 w-3.5 text-slate-400" />
          {summary ? `${summary.total_distance_miles} mi` : `${route.distance_km} km`}
        </span>
        <span className="inline-flex items-center gap-1 font-medium">
          <Clock className="h-3.5 w-3.5 text-slate-400" />
          {route.estimated_travel_time}
        </span>
      </div>

      {summary && (
        <div className="mt-2.5 grid grid-cols-3 gap-2 border-t border-slate-100 pt-2 text-[11px]">
          <div>
            <p className="text-slate-500">High Risk</p>
            <p className="font-semibold text-slate-900">
              {summary.risk_miles.high} mi
            </p>
          </div>
          <div>
            <p className="text-slate-500">Severe</p>
            <p className="font-semibold text-slate-900">
              {summary.risk_miles.severe} mi
            </p>
          </div>
          <div>
            <p className="text-slate-500">Weather Data</p>
            <p className="font-semibold text-slate-900">
              {summary.weather_coverage_percent}%
            </p>
          </div>
        </div>
      )}
    </button>
  )
}
