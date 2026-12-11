import { useEffect, useMemo, useState } from 'react'
import { ChevronDown, Loader2 } from 'lucide-react'
import Navbar from '../components/layout/Navbar'
import RouteMap from '../components/map/RouteMap'
import CheckpointList from '../components/routes/CheckpointList'
import RecommendedRouteCard from '../components/routes/RecommendedRouteCard'
import RouteForm from '../components/routes/RouteForm'
import RouteList from '../components/routes/RouteList'
import ForecastControls from '../components/weather/ForecastControls'
import WeatherSummary from '../components/weather/WeatherSummary'
import { analyzeRoutes, getHealthStatus } from '../services/api'

function getLocalDateStr(date) {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

function getLocalTimeStr(date) {
  const hours = String(date.getHours()).padStart(2, '0')
  const mins = String(date.getMinutes()).padStart(2, '0')
  return `${hours}:${mins}`
}

function getDefaultDeparture() {
  const target = new Date(Date.now() + 15 * 60 * 1000)
  return {
    date: getLocalDateStr(target),
    time: getLocalTimeStr(target),
  }
}

function buildTimezoneAwareIso(dateStr, timeStr) {
  const localDate = new Date(`${dateStr}T${timeStr}:00`)
  const offsetMinutes = -localDate.getTimezoneOffset()
  const sign = offsetMinutes >= 0 ? '+' : '-'
  const absMinutes = Math.abs(offsetMinutes)
  const hours = String(Math.floor(absMinutes / 60)).padStart(2, '0')
  const mins = String(absMinutes % 60).padStart(2, '0')
  return `${dateStr}T${timeStr}:00${sign}${hours}:${mins}`
}

export default function Dashboard() {
  const [healthStatus, setHealthStatus] = useState('loading')
  const [origin, setOrigin] = useState('')
  const [destination, setDestination] = useState('')
  const [originLocation, setOriginLocation] = useState(null)
  const [destinationLocation, setDestinationLocation] = useState(null)
  const [departureDate, setDepartureDate] = useState(
    () => getDefaultDeparture().date
  )
  const [departureTime, setDepartureTime] = useState(
    () => getDefaultDeparture().time
  )
  const [checkpointInterval, setCheckpointInterval] = useState(25)
  const [loadWeight, setLoadWeight] = useState('35000')
  const [originPlace, setOriginPlace] = useState(null)
  const [destinationPlace, setDestinationPlace] = useState(null)
  const [routes, setRoutes] = useState([])
  const [recommendation, setRecommendation] = useState(null)
  const [selectedRouteId, setSelectedRouteId] = useState(null)
  const [forecastHour, setForecastHour] = useState(0)
  const [weatherVariable, setWeatherVariable] = useState('risk')
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true

    getHealthStatus()
      .then(() => {
        if (active) setHealthStatus('connected')
      })
      .catch(() => {
        if (active) setHealthStatus('error')
      })

    return () => {
      active = false
    }
  }, [])

  const selectedRoute = useMemo(
    () => routes.find((route) => route.id === selectedRouteId) || null,
    [routes, selectedRouteId]
  )

  const handleSwap = () => {
    setOrigin(destination)
    setDestination(origin)
    setOriginLocation(destinationLocation)
    setDestinationLocation(originLocation)
    setError('')
  }

  const handleAnalyzeRoutes = async () => {
    const parsedWeight = Number(loadWeight)

    if (!originLocation) {
      setError('Please select a starting point from the location suggestions.')
      return
    }

    if (!destinationLocation) {
      setError('Please select a destination from the location suggestions.')
      return
    }

    if (
      originLocation.coordinates[0] === destinationLocation.coordinates[0] &&
      originLocation.coordinates[1] === destinationLocation.coordinates[1]
    ) {
      setError('Starting point and destination must be different locations.')
      return
    }

    if (!departureDate || !departureTime) {
      setError('Please select a departure date and time.')
      return
    }

    const selectedDateTime = new Date(`${departureDate}T${departureTime}:00`)
    if (
      Number.isNaN(selectedDateTime.getTime()) ||
      selectedDateTime.getTime() < Date.now() - 2 * 60 * 1000
    ) {
      setError('Departure date and time cannot be in the past.')
      return
    }

    if (!Number.isFinite(parsedWeight) || parsedWeight <= 0) {
      setError('Truck load weight must be a number greater than 0 lb.')
      return
    }

    setIsLoading(true)
    setError('')

    try {
      const departureDatetime = buildTimezoneAwareIso(
        departureDate,
        departureTime
      )
      const data = await analyzeRoutes({
        origin_location: {
          place_name: originLocation.place_name,
          coordinates: originLocation.coordinates,
        },
        destination_location: {
          place_name: destinationLocation.place_name,
          coordinates: destinationLocation.coordinates,
        },
        departure_datetime: departureDatetime,
        checkpoint_interval_miles: checkpointInterval,
        load_weight_lb: parsedWeight,
      })

      const returnedRoutes = data.routes || []
      const rec = data.recommendation || null
      setOriginPlace(data.origin || null)
      setDestinationPlace(data.destination || null)
      setRoutes(returnedRoutes)
      setRecommendation(rec)
      setSelectedRouteId(
        rec?.recommended_route_id || returnedRoutes[0]?.id || null
      )
      setForecastHour(0)
    } catch (err) {
      const message =
        err.response?.data?.message ||
        err.message ||
        'Unable to find routes right now. Please try again.'
      setError(message)
      setRoutes([])
      setRecommendation(null)
      setSelectedRouteId(null)
      setOriginPlace(null)
      setDestinationPlace(null)
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <div className="flex min-h-screen flex-col bg-[#f8f8f6] text-slate-900">
      <Navbar healthStatus={healthStatus} />

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6">
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="space-y-6 lg:col-span-4">
            <RouteForm
              origin={origin}
              destination={destination}
              originLocation={originLocation}
              destinationLocation={destinationLocation}
              departureDate={departureDate}
              departureTime={departureTime}
              checkpointInterval={checkpointInterval}
              loadWeight={loadWeight}
              onOriginChange={setOrigin}
              onDestinationChange={setDestination}
              onOriginSelect={setOriginLocation}
              onDestinationSelect={setDestinationLocation}
              onDepartureDateChange={setDepartureDate}
              onDepartureTimeChange={setDepartureTime}
              onCheckpointIntervalChange={setCheckpointInterval}
              onLoadWeightChange={setLoadWeight}
              onSwap={handleSwap}
              onSubmit={handleAnalyzeRoutes}
              isLoading={isLoading}
              error={error}
            />

            <RouteList
              routes={routes}
              selectedRouteId={selectedRouteId}
              recommendation={recommendation}
              onSelectRoute={setSelectedRouteId}
              originPlace={originPlace}
              destinationPlace={destinationPlace}
            />
          </div>

          <div className="space-y-6 lg:col-span-8">
            <RecommendedRouteCard
              recommendation={recommendation}
              routes={routes}
              selectedRoute={selectedRoute}
            />

            <div className="relative">
              <RouteMap
                routes={routes}
                selectedRouteId={selectedRouteId}
                onSelectRoute={setSelectedRouteId}
                originPlace={originPlace}
                destinationPlace={destinationPlace}
                forecastHour={forecastHour}
                weatherVariable={weatherVariable}
              />

              {isLoading && (
                <div className="absolute inset-0 z-[1000] flex items-center justify-center rounded-lg bg-white/75 backdrop-blur-xs">
                  <div className="flex items-center gap-3 rounded-md border border-slate-200 bg-white px-4 py-3 text-sm font-medium text-slate-900 shadow-md">
                    <Loader2 className="h-4 w-4 animate-spin text-[#0f4c81]" />
                    <span>Finding routes and checking road weather...</span>
                  </div>
                </div>
              )}
            </div>

            {selectedRoute && (
              <>
                <ForecastControls
                  forecastHour={forecastHour}
                  onForecastHourChange={setForecastHour}
                  weatherVariable={weatherVariable}
                  onWeatherVariableChange={setWeatherVariable}
                  selectedRoute={selectedRoute}
                  disabled={isLoading}
                />
                <WeatherSummary route={selectedRoute} />
                <CheckpointList route={selectedRoute} />

                <details className="rounded-lg border border-slate-200 bg-white p-4 shadow-xs">
                  <summary className="flex cursor-pointer list-none items-center justify-between text-xs font-semibold uppercase tracking-wide text-slate-600">
                    <span>Technical Details (Developer &amp; Reviewer View)</span>
                    <ChevronDown className="h-4 w-4 text-slate-400" />
                  </summary>
                  <div className="mt-3 space-y-2 border-t border-slate-100 pt-3 text-xs text-slate-600">
                    <p>
                      <span className="font-semibold text-slate-800">Selected Route ID:</span>{' '}
                      {selectedRoute.id} |{' '}
                      <span className="font-semibold text-slate-800">Average Risk Score:</span>{' '}
                      {selectedRoute.risk_summary?.average_risk_score ?? 'N/A'} |{' '}
                      <span className="font-semibold text-slate-800">Covered Distance:</span>{' '}
                      {selectedRoute.risk_summary?.covered_distance_miles} mi
                    </p>
                    <p>
                      <span className="font-semibold text-slate-800">Routing &amp; ETA Note:</span>{' '}
                      Routes use Mapbox standard driving directions (not truck-specific restrictions)
                      and linear ETA interpolation over total route duration.
                    </p>
                  </div>
                </details>
              </>
            )}
          </div>
        </div>
      </main>

      <footer className="border-t border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2 px-4 py-3 text-xs text-slate-500 sm:px-6">
          <span>Spotter — Plan your journey. Check the weather. Travel safer.</span>
          <span>Forecast data provided by Open-Meteo</span>
        </div>
      </footer>
    </div>
  )
}
