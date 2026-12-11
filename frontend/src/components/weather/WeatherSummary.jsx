import { CloudRain, Snowflake, Wind } from 'lucide-react'
import { getRiskMeta } from '../routes/riskStyles'

const BREAKDOWN_ORDER = [
  { key: 'low', label: 'Good Conditions' },
  { key: 'moderate', label: 'Drive with Caution' },
  { key: 'high', label: 'High Risk' },
  { key: 'severe', label: 'Severe Conditions' },
  { key: 'no_travel', label: 'Do Not Travel' },
  { key: 'unavailable', label: 'Weather Unavailable' },
]

export default function WeatherSummary({ route }) {
  if (!route) return null

  const checkpoints = route.checkpoints || []
  const available = checkpoints.filter((cp) => cp.weather_status === 'available')
  const summary = route.risk_summary

  const maxWind =
    available.length > 0
      ? Math.max(...available.map((cp) => cp.weather?.wind_speed_mph ?? 0))
      : null
  const maxRain =
    available.length > 0
      ? Math.max(...available.map((cp) => cp.weather?.rain_in_per_hour ?? 0))
      : null
  const maxSnow =
    available.length > 0
      ? Math.max(...available.map((cp) => cp.weather?.snowfall_in_per_hour ?? 0))
      : null

  return (
    <section className="rounded-lg border border-slate-200 bg-white p-5 shadow-xs">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-base font-semibold text-slate-900">
          Driving Conditions Along {route.name}
        </h3>
        {summary && (
          <span className="text-xs font-medium text-slate-600">
            Weather data available for {summary.covered_distance_miles} of{' '}
            {summary.total_distance_miles} miles ({summary.weather_coverage_percent}%)
          </span>
        )}
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <div className="rounded-md border border-slate-200 bg-slate-50 p-3.5">
          <div className="flex items-center gap-2 text-xs font-medium text-slate-600">
            <Wind className="h-4 w-4 text-slate-500" />
            <span>Strongest Wind</span>
          </div>
          <p className="mt-1 text-lg font-bold text-slate-900">
            {maxWind !== null ? `${maxWind.toFixed(1)} mph` : 'Unavailable'}
          </p>
        </div>

        <div className="rounded-md border border-slate-200 bg-slate-50 p-3.5">
          <div className="flex items-center gap-2 text-xs font-medium text-slate-600">
            <CloudRain className="h-4 w-4 text-slate-500" />
            <span>Heaviest Rain</span>
          </div>
          <p className="mt-1 text-lg font-bold text-slate-900">
            {maxRain !== null ? `${maxRain.toFixed(3)} in/hr` : 'Unavailable'}
          </p>
        </div>

        <div className="rounded-md border border-slate-200 bg-slate-50 p-3.5">
          <div className="flex items-center gap-2 text-xs font-medium text-slate-600">
            <Snowflake className="h-4 w-4 text-slate-500" />
            <span>Heaviest Snow</span>
          </div>
          <p className="mt-1 text-lg font-bold text-slate-900">
            {maxSnow !== null ? `${maxSnow.toFixed(3)} in/hr` : 'Unavailable'}
          </p>
        </div>
      </div>

      {summary && (
        <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
          {BREAKDOWN_ORDER.map(({ key, label }) => {
            const meta = getRiskMeta(key)
            const miles = summary.risk_miles[key] ?? 0
            return (
              <div
                key={key}
                className="rounded-md border border-slate-200 bg-slate-50 p-2.5"
              >
                <div className="flex items-center gap-1.5">
                  <span
                    className="h-2.5 w-2.5 shrink-0 rounded-full"
                    style={{ backgroundColor: meta.color }}
                  />
                  <span className="truncate text-[11px] font-medium text-slate-700">
                    {label}
                  </span>
                </div>
                <p className="mt-1 text-sm font-bold text-slate-900">
                  {miles} mi
                </p>
              </div>
            )
          })}
        </div>
      )}
    </section>
  )
}
