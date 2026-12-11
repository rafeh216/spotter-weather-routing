import { Clock, CloudRain, ShieldAlert, Snowflake, Wind } from 'lucide-react'

const PRESET_HOURS = [
  { hour: 0, label: 'Current' },
  { hour: 6, label: 'In 6 Hours' },
  { hour: 12, label: 'In 12 Hours' },
  { hour: 24, label: 'In 24 Hours' },
  { hour: 48, label: 'In 48 Hours' },
]

const WEATHER_VARIABLES = [
  { id: 'risk', label: 'Overall Conditions', icon: ShieldAlert },
  { id: 'wind', label: 'Wind', icon: Wind },
  { id: 'rain', label: 'Rain', icon: CloudRain },
  { id: 'snow', label: 'Snow', icon: Snowflake },
]

const LEGENDS = {
  risk: [
    { label: 'Good Conditions', color: '#16a34a' },
    { label: 'Caution', color: '#eab308' },
    { label: 'High Risk', color: '#ea580c' },
    { label: 'Severe', color: '#dc2626' },
    { label: 'Do Not Travel', color: '#7f1d1d' },
    { label: 'Unavailable', color: '#64748b' },
  ],
  wind: [
    { label: '<25 mph', color: '#16a34a' },
    { label: '25–34 mph', color: '#eab308' },
    { label: '35–44 mph', color: '#ea580c' },
    { label: '45–54 mph', color: '#dc2626' },
    { label: '≥55 mph', color: '#7f1d1d' },
    { label: 'Unavailable', color: '#64748b' },
  ],
  rain: [
    { label: '<0.10 in/hr', color: '#16a34a' },
    { label: '0.10–0.25 in/hr', color: '#eab308' },
    { label: '0.25–0.50 in/hr', color: '#ea580c' },
    { label: '0.50–1.00 in/hr', color: '#dc2626' },
    { label: '>1.00 in/hr', color: '#7f1d1d' },
    { label: 'Unavailable', color: '#64748b' },
  ],
  snow: [
    { label: '<0.5 in/hr', color: '#16a34a' },
    { label: '0.5–1.0 in/hr', color: '#eab308' },
    { label: '1.0–2.0 in/hr', color: '#ea580c' },
    { label: '2.0–3.0 in/hr', color: '#dc2626' },
    { label: '>3.0 in/hr', color: '#7f1d1d' },
    { label: 'Unavailable', color: '#64748b' },
  ],
}

function formatForecastTimestamp(isoString) {
  if (!isoString) return null
  const date = new Date(isoString)
  if (Number.isNaN(date.getTime())) return isoString
  return date.toLocaleString([], {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export default function ForecastControls({
  forecastHour,
  onForecastHourChange,
  weatherVariable,
  onWeatherVariableChange,
  selectedRoute,
  disabled,
}) {
  const sampleForecast =
    selectedRoute?.checkpoints?.[0]?.weather_forecast?.[forecastHour] || null
  const formattedTime = formatForecastTimestamp(sampleForecast?.forecast_time)
  const legendItems = LEGENDS[weatherVariable] || LEGENDS.risk

  return (
    <section className="rounded-lg border border-slate-200 bg-white p-4 shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
        <div className="flex items-center gap-2">
          <Clock className="h-4 w-4 text-[#0f4c81]" />
          <h3 className="text-sm font-semibold text-slate-900">
            Check Weather Along Your Route
          </h3>
        </div>
        <div className="text-xs font-medium text-slate-700">
          {forecastHour === 0 ? 'Current' : `In ${forecastHour} Hours`}
          {formattedTime && (
            <span className="ml-2 text-slate-500">({formattedTime})</span>
          )}
        </div>
      </div>

      <div className="mt-3 grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="space-y-2.5">
          <input
            type="range"
            min={0}
            max={48}
            step={1}
            value={forecastHour}
            disabled={disabled}
            onChange={(e) => onForecastHourChange(Number(e.target.value))}
            aria-label="Forecast time"
            className="h-2 w-full cursor-pointer appearance-none rounded-lg bg-slate-200 accent-[#0f4c81] disabled:cursor-not-allowed disabled:opacity-50"
          />

          <div className="flex flex-wrap items-center gap-1.5">
            {PRESET_HOURS.map(({ hour, label }) => (
              <button
                key={hour}
                type="button"
                disabled={disabled}
                onClick={() => onForecastHourChange(hour)}
                className={`rounded-md border px-2.5 py-1 text-xs font-medium transition disabled:opacity-50 ${
                  forecastHour === hour
                    ? 'border-[#0f4c81] bg-[#0f4c81] text-white'
                    : 'border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100'
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>

        <div className="space-y-2.5">
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            {WEATHER_VARIABLES.map(({ id, label, icon: Icon }) => (
              <button
                key={id}
                type="button"
                disabled={disabled}
                onClick={() => onWeatherVariableChange(id)}
                className={`inline-flex items-center justify-center gap-1.5 rounded-md border px-2.5 py-1.5 text-xs font-medium transition disabled:opacity-50 ${
                  weatherVariable === id
                    ? 'border-[#0f4c81] bg-sky-50 text-[#0f4c81]'
                    : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                <span>{label}</span>
              </button>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            {legendItems.map((item) => (
              <div
                key={item.label}
                className="flex items-center gap-1.5 text-[11px] text-slate-600"
              >
                <span
                  className="h-2.5 w-2.5 rounded-full"
                  style={{ backgroundColor: item.color }}
                />
                <span>{item.label}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  )
}
