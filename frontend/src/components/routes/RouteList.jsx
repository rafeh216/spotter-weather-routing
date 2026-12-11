import RouteCard from './RouteCard'

export default function RouteList({
  routes,
  selectedRouteId,
  recommendation,
  onSelectRoute,
  originPlace,
  destinationPlace,
}) {
  return (
    <section className="rounded-lg border border-slate-200 bg-white p-5 shadow-xs">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-base font-semibold text-slate-900">
          Available Routes
        </h2>
        {routes.length > 0 && (
          <span className="text-xs font-medium text-slate-500">
            {routes.length} {routes.length === 1 ? 'route' : 'routes'}
          </span>
        )}
      </div>

      {routes.length === 0 ? (
        <div className="rounded-md border border-dashed border-slate-200 bg-slate-50 px-4 py-6 text-center">
          <p className="text-sm font-medium text-slate-700">
            No routes loaded yet
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Select your starting point and destination from the suggestions to compare routes.
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {routes.length < 3 && (
            <p className="rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-[11px] text-slate-600">
              {routes.length === 1
                ? 'Only 1 driving route was available for this journey (up to 3 supported).'
                : `${routes.length} route alternatives were available for this journey (up to 3 supported).`}
            </p>
          )}

          {originPlace && destinationPlace && (
            <div className="rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-600">
              <p className="truncate">
                <span className="font-semibold text-slate-800">From:</span>{' '}
                {originPlace.place_name}
              </p>
              <p className="mt-0.5 truncate">
                <span className="font-semibold text-slate-800">To:</span>{' '}
                {destinationPlace.place_name}
              </p>
            </div>
          )}

          <div className="space-y-2.5">
            {routes.map((route, index) => (
              <RouteCard
                key={route.id}
                route={route}
                index={index}
                isSelected={route.id === selectedRouteId}
                isRecommended={
                  recommendation?.recommended_route_id === route.id
                }
                onSelect={onSelectRoute}
              />
            ))}
          </div>
        </div>
      )}
    </section>
  )
}
