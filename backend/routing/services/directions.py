import requests
from .exceptions import DirectionsError, ExternalAPIError, MapboxConfigError
from .geocoding import REQUEST_TIMEOUT_SECONDS, get_mapbox_token

MAPBOX_DIRECTIONS_URL = 'https://api.mapbox.com/directions/v5/mapbox/driving'
MAX_ROUTES = 3


def format_duration(seconds):
    total_minutes = max(1, round(seconds / 60)) if seconds > 0 else 0
    hours, minutes = divmod(total_minutes, 60)
    if hours and minutes:
        return f'{hours}h {minutes}m'
    if hours:
        return f'{hours}h'
    return f'{minutes}m'


def _request_mapbox_directions(coordinates_path, token, exclude=None):
    params = {
        'alternatives': 'true',
        'geometries': 'geojson',
        'overview': 'full',
        'steps': 'false',
        'access_token': token,
    }
    if exclude:
        params['exclude'] = exclude

    url = f'{MAPBOX_DIRECTIONS_URL}/{coordinates_path}'

    try:
        response = requests.get(url, params=params, timeout=REQUEST_TIMEOUT_SECONDS)
    except requests.Timeout as exc:
        raise ExternalAPIError(
            'Route calculation timed out while contacting Mapbox.',
            status_code=504,
        ) from exc
    except requests.RequestException as exc:
        raise ExternalAPIError(
            'Unable to reach Mapbox Directions service.',
            status_code=502,
        ) from exc

    if response.status_code in (401, 403):
        raise MapboxConfigError(
            'Mapbox rejected the configured access token. Verify MAPBOX_ACCESS_TOKEN in backend/.env.'
        )

    if response.status_code == 422:
        raise DirectionsError(
            'No drivable route could be calculated for the provided locations.',
            status_code=422,
        )

    if response.status_code != 200:
        raise ExternalAPIError(
            f'Mapbox Directions service returned HTTP {response.status_code}.',
            status_code=502,
        )

    data = response.json()
    if data.get('code') != 'Ok':
        raise DirectionsError(
            data.get('message') or 'No driving routes found between the specified locations.',
            status_code=404,
        )

    return data.get('routes') or []


def _route_signature(route):
    distance_meters = round(float(route.get('distance', 0)), 1)
    duration_seconds = round(float(route.get('duration', 0)))
    coords = (route.get('geometry') or {}).get('coordinates') or []
    mid = tuple(round(v, 3) for v in coords[len(coords) // 2]) if coords else ()
    return (round(distance_meters, -1), round(duration_seconds, -1), mid)


def get_driving_routes(origin_coords, destination_coords):
    token = get_mapbox_token()
    origin_lon, origin_lat = origin_coords
    dest_lon, dest_lat = destination_coords
    coordinates_path = f'{origin_lon},{origin_lat};{dest_lon},{dest_lat}'

    raw_routes = _request_mapbox_directions(coordinates_path, token)
    if not raw_routes:
        raise DirectionsError(
            'No driving routes found between the specified locations.',
            status_code=404,
        )

    normalized_routes = []
    seen_signatures = set()

    def add_candidates(candidates):
        for route in candidates:
            sig = _route_signature(route)
            if sig in seen_signatures:
                continue
            seen_signatures.add(sig)

            distance_meters = round(float(route.get('distance', 0)), 1)
            duration_seconds = round(float(route.get('duration', 0)))
            index = len(normalized_routes) + 1

            normalized_routes.append({
                'id': f'route-{index}',
                'name': f'Route {index}',
                'distance_meters': distance_meters,
                'distance_km': round(distance_meters / 1000, 2),
                'duration_seconds': duration_seconds,
                'duration_minutes': round(duration_seconds / 60, 1),
                'estimated_travel_time': format_duration(duration_seconds),
                'geometry': route.get('geometry') or {},
                'origin_coordinates': [origin_lon, origin_lat],
                'destination_coordinates': [dest_lon, dest_lat],
            })
            if len(normalized_routes) >= MAX_ROUTES:
                return

    add_candidates(raw_routes)

    for exclusion in ('toll', 'motorway'):
        if len(normalized_routes) >= MAX_ROUTES:
            break
        try:
            extra_routes = _request_mapbox_directions(
                coordinates_path, token, exclude=exclusion
            )
            add_candidates(extra_routes)
        except DirectionsError:
            continue

    return normalized_routes
