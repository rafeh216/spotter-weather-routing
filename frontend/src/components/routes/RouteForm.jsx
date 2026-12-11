import {
  AlertCircle,
  ArrowUpDown,
  Calendar,
  Clock,
  Loader2,
  MapPin,
  Navigation,
} from 'lucide-react'
import LocationAutocomplete from './LocationAutocomplete'

const INTERVAL_OPTIONS = [10, 25, 50]

function getTodayDate() {
  const now = new Date()
  const year = now.getFullYear()
  const month = String(now.getMonth() + 1).padStart(2, '0')
  const day = String(now.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

function getCurrentTime() {
  const now = new Date()
  const hours = String(now.getHours()).padStart(2, '0')
  const mins = String(now.getMinutes()).padStart(2, '0')
  return `${hours}:${mins}`
}

export default function RouteForm({
  origin,
  destination,
  originLocation,
  destinationLocation,
  departureDate,
  departureTime,
  checkpointInterval,
  loadWeight,
  onOriginChange,
  onDestinationChange,
  onOriginSelect,
  onDestinationSelect,
  onDepartureDateChange,
  onDepartureTimeChange,
  onCheckpointIntervalChange,
  onLoadWeightChange,
  onSwap,
  onSubmit,
  isLoading,
  error,
}) {
  const handleSubmit = (event) => {
    event.preventDefault()
    if (isLoading) return
    onSubmit()
  }

  return (
    <section className="rounded-lg border border-slate-200 bg-white p-5 shadow-xs">
      <h2 className="text-base font-semibold text-slate-900">
        Safer Route Planning
      </h2>
      <p className="mt-0.5 text-xs text-slate-500">
        Enter your trip details and select locations from the suggestions.
      </p>

      <form onSubmit={handleSubmit} className="mt-4 space-y-3.5" noValidate>
        <LocationAutocomplete
          id="origin-input"
          label="Starting Point"
          placeholder="Start typing a city (e.g. Islamabad)"
          value={origin}
          selectedLocation={originLocation}
          onInputChange={onOriginChange}
          onSelectLocation={onOriginSelect}
          disabled={isLoading}
          icon={MapPin}
          iconClassName="text-emerald-600"
        />

        <div className="flex justify-end">
          <button
            type="button"
            onClick={onSwap}
            disabled={isLoading}
            title="Swap starting point and destination"
            className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <ArrowUpDown className="h-3.5 w-3.5" />
            Swap Locations
          </button>
        </div>

        <LocationAutocomplete
          id="destination-input"
          label="Destination"
          placeholder="Start typing a city (e.g. Lahore)"
          value={destination}
          selectedLocation={destinationLocation}
          onInputChange={onDestinationChange}
          onSelectLocation={onDestinationSelect}
          disabled={isLoading}
          icon={Navigation}
          iconClassName="text-red-600"
        />

        <div className="grid grid-cols-2 gap-3">
          <div>
            <label
              htmlFor="departure-date"
              className="mb-1 block text-xs font-medium text-slate-700"
            >
              Departure Date
            </label>
            <div className="relative">
              <Calendar className="pointer-events-none absolute top-1/2 left-2.5 h-3.5 w-3.5 -translate-y-1/2 text-slate-500" />
              <input
                id="departure-date"
                type="date"
                min={getTodayDate()}
                value={departureDate}
                onChange={(e) => onDepartureDateChange(e.target.value)}
                disabled={isLoading}
                className="w-full rounded-md border border-slate-300 bg-white py-2 pr-2 pl-8 text-xs text-slate-900 focus:border-[#0f4c81] focus:ring-1 focus:ring-[#0f4c81] focus:outline-none disabled:bg-slate-50"
              />
            </div>
          </div>

          <div>
            <label
              htmlFor="departure-time"
              className="mb-1 block text-xs font-medium text-slate-700"
            >
              Departure Time
            </label>
            <div className="relative">
              <Clock className="pointer-events-none absolute top-1/2 left-2.5 h-3.5 w-3.5 -translate-y-1/2 text-slate-500" />
              <input
                id="departure-time"
                type="time"
                min={departureDate === getTodayDate() ? getCurrentTime() : undefined}
                value={departureTime}
                onChange={(e) => onDepartureTimeChange(e.target.value)}
                disabled={isLoading}
                className="w-full rounded-md border border-slate-300 bg-white py-2 pr-2 pl-8 text-xs text-slate-900 focus:border-[#0f4c81] focus:ring-1 focus:ring-[#0f4c81] focus:outline-none disabled:bg-slate-50"
              />
            </div>
          </div>
        </div>

        <div>
          <label
            htmlFor="load-weight"
            className="mb-1 block text-xs font-medium text-slate-700"
          >
            Truck Load Weight (lb)
          </label>
          <input
            id="load-weight"
            type="number"
            min="1"
            step="100"
            value={loadWeight}
            onChange={(e) => onLoadWeightChange(e.target.value)}
            placeholder="35000"
            disabled={isLoading}
            className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder-slate-400 focus:border-[#0f4c81] focus:ring-1 focus:ring-[#0f4c81] focus:outline-none disabled:bg-slate-50"
          />
          <p className="mt-1 text-[11px] text-slate-500">
            Enter the total weight of your cargo in pounds.
          </p>
        </div>

        <div>
          <label
            htmlFor="checkpoint-interval"
            className="mb-1 block text-xs font-medium text-slate-700"
          >
            Weather Checkpoint Distance
          </label>
          <select
            id="checkpoint-interval"
            value={checkpointInterval}
            onChange={(e) => onCheckpointIntervalChange(Number(e.target.value))}
            disabled={isLoading}
            className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-[#0f4c81] focus:ring-1 focus:ring-[#0f4c81] focus:outline-none disabled:bg-slate-50"
          >
            {INTERVAL_OPTIONS.map((miles) => (
              <option key={miles} value={miles}>
                Every {miles} miles
              </option>
            ))}
          </select>
        </div>

        {error && (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-md border border-red-200 bg-red-50 p-3 text-xs text-red-800"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
            <span>{error}</span>
          </div>
        )}

        <button
          type="submit"
          disabled={isLoading}
          className="flex w-full items-center justify-center gap-2 rounded-md bg-[#0f4c81] px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-[#0c3d68] disabled:cursor-not-allowed disabled:opacity-60"
        >
          {isLoading ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" />
              Checking Routes &amp; Weather...
            </>
          ) : (
            'Find Safer Routes'
          )}
        </button>
      </form>
    </section>
  )
}
