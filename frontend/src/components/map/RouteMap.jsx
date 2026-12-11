import { useEffect, useMemo } from 'react'
import L from 'leaflet'
import {
  Circle,
  CircleMarker,
  MapContainer,
  Polyline,
  Popup,
  TileLayer,
  useMap,
} from 'react-leaflet'
import { getRiskMeta } from '../routes/riskStyles'
import { getRouteColor } from '../routes/routeColors'

const DEFAULT_CENTER = [32.6, 73.7]
const DEFAULT_ZOOM = 6
const MAX_HEATMAP_POINTS = 45

function toLatLngs(geojsonCoordinates = []) {
  return geojsonCoordinates.map(([lon, lat]) => [lat, lon])
}

function formatPopupTime(isoString) {
  if (!isoString) return 'Unavailable'
  const date = new Date(isoString)
  if (Number.isNaN(date.getTime())) return isoString
  return date.toLocaleString([], {
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  })
}

function describePrecip(value) {
  if (value === null || value === undefined) return 'Unavailable'
  if (value === 0) return 'None (0 in/hr)'
  if (value < 0.1) return `Light (${value} in/hr)`
  if (value < 0.25) return `Moderate (${value} in/hr)`
  return `Heavy (${value} in/hr)`
}

function getVariableColor(forecastEntry, weatherVariable) {
  if (!forecastEntry || forecastEntry.weather_status !== 'available') {
    return '#64748b'
  }
  if (weatherVariable === 'wind') {
    const w = forecastEntry.wind_speed_mph
    if (w === null || w === undefined) return '#64748b'
    if (w >= 55) return '#7f1d1d'
    if (w >= 45) return '#dc2626'
    if (w >= 35) return '#ea580c'
    if (w >= 25) return '#eab308'
    return '#16a34a'
  }
  if (weatherVariable === 'rain') {
    const r = forecastEntry.rain_in_per_hour
    if (r === null || r === undefined) return '#64748b'
    if (r > 1.0) return '#7f1d1d'
    if (r >= 0.5) return '#dc2626'
    if (r >= 0.25) return '#ea580c'
    if (r >= 0.1) return '#eab308'
    return '#16a34a'
  }
  if (weatherVariable === 'snow') {
    const s = forecastEntry.snowfall_in_per_hour
    if (s === null || s === undefined) return '#64748b'
    if (s > 3.0) return '#7f1d1d'
    if (s >= 2.0) return '#dc2626'
    if (s >= 1.0) return '#ea580c'
    if (s >= 0.5) return '#eab308'
    return '#16a34a'
  }
  return getRiskMeta(forecastEntry.risk_level).color
}

function sampleCheckpoints(checkpoints) {
  if (checkpoints.length <= MAX_HEATMAP_POINTS) return checkpoints
  const step = Math.ceil(checkpoints.length / MAX_HEATMAP_POINTS)
  return checkpoints.filter(
    (_, idx) => idx === 0 || idx === checkpoints.length - 1 || idx % step === 0
  )
}

function FitMapBounds({ routes, originPlace, destinationPlace }) {
  const map = useMap()

  useEffect(() => {
    const points = []

    routes.forEach((route) => {
      const coords = route.geometry?.coordinates || []
      coords.forEach(([lon, lat]) => {
        points.push([lat, lon])
      })
    })

    if (originPlace?.coordinates) {
      points.push([originPlace.coordinates[1], originPlace.coordinates[0]])
    }
    if (destinationPlace?.coordinates) {
      points.push([
        destinationPlace.coordinates[1],
        destinationPlace.coordinates[0],
      ])
    }

    if (points.length > 0) {
      const bounds = L.latLngBounds(points)
      map.fitBounds(bounds, { padding: [40, 40] })
    }
  }, [map, routes, originPlace, destinationPlace])

  return null
}

export default function RouteMap({
  routes,
  selectedRouteId,
  onSelectRoute,
  originPlace,
  destinationPlace,
  forecastHour = 0,
  weatherVariable = 'risk',
}) {
  const orderedRoutes = useMemo(() => {
    return [...routes]
      .map((route, originalIndex) => ({
        route,
        originalIndex,
        isSelected: route.id === selectedRouteId,
        positions: toLatLngs(route.geometry?.coordinates),
      }))
      .sort((a, b) => Number(a.isSelected) - Number(b.isSelected))
  }, [routes, selectedRouteId])

  const selectedRoute = useMemo(
    () => routes.find((route) => route.id === selectedRouteId) || null,
    [routes, selectedRouteId]
  )

  const heatmapCheckpoints = useMemo(() => {
    const cps = sampleCheckpoints(selectedRoute?.checkpoints || [])
    return cps.map((cp) => {
      const forecast = cp.weather_forecast?.[forecastHour] || null
      const color = getVariableColor(forecast, weatherVariable)
      return { cp, forecast, color }
    })
  }, [selectedRoute, forecastHour, weatherVariable])

  const intermediateMarkers = useMemo(() => {
    if (heatmapCheckpoints.length <= 2) return []
    return heatmapCheckpoints.slice(1, -1)
  }, [heatmapCheckpoints])

  const originLatLng = originPlace?.coordinates
    ? [originPlace.coordinates[1], originPlace.coordinates[0]]
    : null

  const destinationLatLng = destinationPlace?.coordinates
    ? [destinationPlace.coordinates[1], destinationPlace.coordinates[0]]
    : null

  return (
    <div className="relative h-[440px] w-full overflow-hidden rounded-lg border border-slate-200 bg-white shadow-xs lg:h-[520px]">
      <MapContainer
        center={DEFAULT_CENTER}
        zoom={DEFAULT_ZOOM}
        className="h-full w-full"
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />

        <FitMapBounds
          routes={routes}
          originPlace={originPlace}
          destinationPlace={destinationPlace}
        />

        {heatmapCheckpoints.map(({ cp, color }) => (
          <Circle
            key={`heat-${cp.checkpoint_id}`}
            center={[cp.latitude, cp.longitude]}
            radius={14000}
            pathOptions={{
              stroke: false,
              fillColor: color,
              fillOpacity: 0.25,
            }}
            interactive={false}
          />
        ))}

        {orderedRoutes.map(({ route, originalIndex, isSelected, positions }) => {
          const color = getRouteColor(originalIndex)
          return (
            <Polyline
              key={route.id}
              positions={positions}
              pathOptions={{
                color,
                weight: isSelected ? 6 : 4,
                opacity: isSelected ? 0.95 : 0.45,
              }}
              eventHandlers={{
                click: () => onSelectRoute(route.id),
              }}
            />
          )
        })}

        {intermediateMarkers.map(({ cp, forecast, color }) => {
          const forecastAvailable = forecast?.weather_status === 'available'
          const etaMeta = getRiskMeta(cp.risk_level)

          return (
            <CircleMarker
              key={cp.checkpoint_id}
              center={[cp.latitude, cp.longitude]}
              radius={6}
              pathOptions={{
                color: '#ffffff',
                weight: 1.5,
                fillColor: color,
                fillOpacity: 0.95,
              }}
            >
              <Popup>
                <div className="min-w-52 space-y-1.5 text-xs text-slate-900">
                  <p className="text-sm font-bold">
                    Weather Checkpoint {cp.sequence}
                  </p>
                  <p className="text-slate-600">
                    Distance: {cp.distance_from_origin_miles} miles from start
                  </p>
                  <p>
                    Estimated arrival:{' '}
                    <span className="font-semibold">
                      {formatPopupTime(cp.estimated_arrival_datetime)}
                    </span>
                  </p>

                  {forecastAvailable ? (
                    <div className="space-y-0.5 rounded bg-slate-50 p-2">
                      <p className="text-[11px] font-medium text-slate-500">
                        Forecast ({forecastHour === 0 ? 'Current' : `In ${forecastHour}h`}):{' '}
                        {formatPopupTime(forecast.forecast_time)}
                      </p>
                      <p>Wind: {forecast.wind_speed_mph ?? 'Unavailable'} mph</p>
                      <p>Rain: {describePrecip(forecast.rain_in_per_hour)}</p>
                      <p>Snow: {describePrecip(forecast.snowfall_in_per_hour)}</p>
                      <p>
                        Overall conditions:{' '}
                        <span className="font-semibold">{etaMeta.label}</span>
                      </p>
                    </div>
                  ) : (
                    <p className="rounded bg-slate-100 p-2 font-medium text-slate-700">
                      Weather data unavailable.
                    </p>
                  )}

                  {cp.load_override_applied && (
                    <p className="rounded border border-orange-200 bg-orange-50 p-1.5 font-medium text-orange-900">
                      Load warning: Your truck&apos;s load increases the wind risk at this checkpoint.
                    </p>
                  )}
                </div>
              </Popup>
            </CircleMarker>
          )
        })}

        {originLatLng && (
          <CircleMarker
            center={originLatLng}
            radius={8}
            pathOptions={{
              color: '#ffffff',
              weight: 2.5,
              fillColor: '#16a34a',
              fillOpacity: 1,
            }}
          >
            <Popup>
              <div className="text-xs text-slate-900">
                <p className="font-bold">Starting Point</p>
                <p>{originPlace.place_name}</p>
              </div>
            </Popup>
          </CircleMarker>
        )}

        {destinationLatLng && (
          <CircleMarker
            center={destinationLatLng}
            radius={8}
            pathOptions={{
              color: '#ffffff',
              weight: 2.5,
              fillColor: '#dc2626',
              fillOpacity: 1,
            }}
          >
            <Popup>
              <div className="text-xs text-slate-900">
                <p className="font-bold">Destination</p>
                <p>{destinationPlace.place_name}</p>
              </div>
            </Popup>
          </CircleMarker>
        )}
      </MapContainer>
    </div>
  )
}
