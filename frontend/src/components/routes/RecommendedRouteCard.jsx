import { AlertTriangle, CheckCircle2, CloudOff, ShieldAlert } from 'lucide-react'
import { getRiskMeta } from './riskStyles'

function buildDriverWarnings(route) {
  if (!route) return []
  const warnings = []
  const summary = route.risk_summary
  const checkpoints = route.checkpoints || []

  if (summary?.risk_miles?.no_travel > 0) {
    warnings.push({
      level: 'no_travel',
      text: 'Do not travel under these conditions.',
    })
  } else if (summary?.risk_miles?.severe > 0) {
    warnings.push({
      level: 'severe',
      text: 'Severe weather detected along this route.',
    })
  }

  const hasStrongWind = checkpoints.some(
    (cp) => cp.weather_status === 'available' && (cp.weather?.wind_speed_mph ?? 0) >= 35
  )
  if (hasStrongWind) {
    warnings.push({
      level: 'high',
      text: 'Strong wind expected ahead. High-profile or heavy trucks should take extra care.',
    })
  }

  const hasHeavyRain = checkpoints.some(
    (cp) => cp.weather_status === 'available' && (cp.weather?.rain_in_per_hour ?? 0) >= 0.25
  )
  if (hasHeavyRain) {
    warnings.push({
      level: 'high',
      text: 'Heavy rainfall may reduce visibility and make roads slippery.',
    })
  }

  if ((summary?.unavailable_distance_miles ?? 0) > 0) {
    warnings.push({
      level: 'unavailable',
      text: 'Weather forecast unavailable for part of this journey.',
    })
  }

  return warnings
}

export default function RecommendedRouteCard({ recommendation, routes, selectedRoute }) {
  if (!recommendation || routes.length === 0) return null

  const recommendedRoute = routes.find(
    (r) => r.id === recommendation.recommended_route_id
  )
  const displayRoute = recommendedRoute || selectedRoute || routes[0]
  const summary = displayRoute?.risk_summary
  const conditionMeta = summary ? getRiskMeta(summary.highest_risk_level) : null
  const highAndSevereMiles = summary
    ? (summary.risk_miles.high + summary.risk_miles.severe).toFixed(2)
    : '0'
  const warnings = buildDriverWarnings(selectedRoute || displayRoute)

  return (
    <section className="rounded-lg border border-slate-200 bg-white p-5 shadow-xs">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          {recommendation.safe_route_available ? (
            <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" />
          ) : (
            <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-red-700" />
          )}
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Best Route for These Conditions
            </p>
            <h2 className="mt-0.5 text-lg font-bold text-slate-900">
              {recommendation.safe_route_available && recommendedRoute
                ? `${recommendedRoute.name} is Recommended`
                : 'No Suitable Route Available'}
            </h2>
          </div>
        </div>

        {conditionMeta && (
          <span
            className={`rounded-md border px-2.5 py-1 text-xs font-semibold ${conditionMeta.badgeClass}`}
          >
            {conditionMeta.label}
          </span>
        )}
      </div>

      <p className="mt-2 text-sm text-slate-700">
        {recommendation.recommendation_explanation}
      </p>

      {displayRoute && summary && (
        <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-5">
          <div className="rounded-md border border-slate-200 bg-slate-50 p-3">
            <p className="text-[11px] font-medium text-slate-500">Total Distance</p>
            <p className="mt-0.5 text-sm font-bold text-slate-900">
              {summary.total_distance_miles} mi
            </p>
          </div>
          <div className="rounded-md border border-slate-200 bg-slate-50 p-3">
            <p className="text-[11px] font-medium text-slate-500">Est. Travel Time</p>
            <p className="mt-0.5 text-sm font-bold text-slate-900">
              {displayRoute.estimated_travel_time}
            </p>
          </div>
          <div className="rounded-md border border-slate-200 bg-slate-50 p-3">
            <p className="text-[11px] font-medium text-slate-500">Driving Conditions</p>
            <p className="mt-0.5 text-sm font-bold text-slate-900">
              {conditionMeta?.label}
            </p>
          </div>
          <div className="rounded-md border border-slate-200 bg-slate-50 p-3">
            <p className="text-[11px] font-medium text-slate-500">High / Severe Miles</p>
            <p className="mt-0.5 text-sm font-bold text-slate-900">
              {highAndSevereMiles} mi
            </p>
          </div>
          <div className="rounded-md border border-slate-200 bg-slate-50 p-3">
            <p className="text-[11px] font-medium text-slate-500">Weather Data</p>
            <p className="mt-0.5 text-sm font-bold text-slate-900">
              {summary.weather_coverage_percent}% available
            </p>
          </div>
        </div>
      )}

      {warnings.length > 0 && (
        <div className="mt-4 space-y-2">
          {warnings.map((w, idx) => (
            <div
              key={idx}
              className={`flex items-center gap-2 rounded-md border px-3 py-2 text-xs font-medium ${
                w.level === 'unavailable'
                  ? 'border-slate-200 bg-slate-50 text-slate-700'
                  : w.level === 'no_travel' || w.level === 'severe'
                    ? 'border-red-200 bg-red-50 text-red-900'
                    : 'border-orange-200 bg-orange-50 text-orange-900'
              }`}
            >
              {w.level === 'unavailable' ? (
                <CloudOff className="h-4 w-4 shrink-0 text-slate-500" />
              ) : (
                <AlertTriangle className="h-4 w-4 shrink-0" />
              )}
              <span>{w.text}</span>
            </div>
          ))}
        </div>
      )}
    </section>
  )
}
