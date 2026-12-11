import { AlertTriangle, Clock, CloudOff, CloudRain, Snowflake, Wind } from 'lucide-react'
import { getRiskMeta } from './riskStyles'

function formatEta(isoString) {
  if (!isoString) return 'N/A'
  const date = new Date(isoString)
  if (Number.isNaN(date.getTime())) return isoString
  return date.toLocaleString([], {
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  })
}

function getDriverAdvice(checkpoint) {
  if (checkpoint.weather_status !== 'available') {
    return 'Weather information is not available for this location and time.'
  }

  const weather = checkpoint.weather || {}
  const wind = weather.wind_speed_mph ?? 0
  const rain = weather.rain_in_per_hour ?? 0
  const snow = weather.snowfall_in_per_hour ?? 0

  if (checkpoint.risk_level === 'no_travel') {
    return 'Do not travel through this area under these weather conditions.'
  }
  if (wind >= 35) {
    return 'Strong winds may make driving difficult for heavy trucks.'
  }
  if (rain >= 0.25) {
    return 'Heavy rain may reduce visibility and make roads slippery.'
  }
  if (snow >= 0.5) {
    return 'Snowfall may reduce traction and slow traffic.'
  }
  if (checkpoint.risk_level === 'moderate') {
    return 'Drive with caution and watch for changing road conditions.'
  }
  return 'Road weather conditions look favorable for travel.'
}

export default function CheckpointCard({ checkpoint }) {
  const isAvailable = checkpoint.weather_status === 'available'
  const weather = checkpoint.weather || {}
  const riskMeta = getRiskMeta(checkpoint.risk_level)

  return (
    <div className="rounded-md border border-slate-200 bg-slate-50/70 p-3.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2.5">
          <span className="text-xs font-bold text-slate-900">
            Weather Checkpoint {checkpoint.sequence}
          </span>
          <span className="text-xs text-slate-600">
            {checkpoint.distance_from_origin_miles} mi
          </span>
          <span className="inline-flex items-center gap-1 text-xs text-slate-600">
            <Clock className="h-3.5 w-3.5 text-slate-400" />
            Est. arrival: {formatEta(checkpoint.estimated_arrival_datetime)}
          </span>
        </div>

        <span
          className={`rounded border px-2 py-0.5 text-[11px] font-semibold ${riskMeta.badgeClass}`}
        >
          {riskMeta.label}
        </span>
      </div>

      {isAvailable ? (
        <div className="mt-2.5 space-y-2">
          <div className="grid grid-cols-3 gap-2 text-xs text-slate-700">
            <div className="flex items-center gap-1.5 rounded border border-slate-200 bg-white px-2.5 py-1.5">
              <Wind className="h-3.5 w-3.5 text-slate-500" />
              <span>
                {weather.wind_speed_mph !== null
                  ? `${weather.wind_speed_mph} mph`
                  : 'Unavailable'}
              </span>
            </div>
            <div className="flex items-center gap-1.5 rounded border border-slate-200 bg-white px-2.5 py-1.5">
              <CloudRain className="h-3.5 w-3.5 text-slate-500" />
              <span>
                {weather.rain_in_per_hour !== null
                  ? `${weather.rain_in_per_hour} in/hr`
                  : 'Unavailable'}
              </span>
            </div>
            <div className="flex items-center gap-1.5 rounded border border-slate-200 bg-white px-2.5 py-1.5">
              <Snowflake className="h-3.5 w-3.5 text-slate-500" />
              <span>
                {weather.snowfall_in_per_hour !== null
                  ? `${weather.snowfall_in_per_hour} in/hr`
                  : 'Unavailable'}
              </span>
            </div>
          </div>

          <p className="text-xs text-slate-600">{getDriverAdvice(checkpoint)}</p>

          {checkpoint.load_override_applied && (
            <div className="flex items-start gap-2 rounded border border-orange-200 bg-orange-50 px-2.5 py-1.5 text-xs font-medium text-orange-900">
              <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-orange-600" />
              <span>
                Extra Risk Due to Load: Your truck&apos;s load increases the weather risk at this checkpoint.
              </span>
            </div>
          )}
        </div>
      ) : (
        <div className="mt-2.5 flex items-center gap-2 rounded border border-slate-200 bg-white px-2.5 py-2 text-xs text-slate-700">
          <CloudOff className="h-3.5 w-3.5 shrink-0 text-slate-500" />
          <span>Weather information is not available for this location and time.</span>
        </div>
      )}
    </div>
  )
}
