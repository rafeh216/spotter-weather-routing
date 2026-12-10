import os
from urllib.parse import quote
import requests
from .exceptions import ExternalAPIError, GeocodingError, MapboxConfigError

MAPBOX_GEOCODING_URL = 'https://api.mapbox.com/geocoding/v5/mapbox.places'
REQUEST_TIMEOUT_SECONDS = 10


def get_mapbox_token():
    token = os.getenv('MAPBOX_ACCESS_TOKEN', '').strip()
    if not token or token == 'your-mapbox-access-token':
        raise MapboxConfigError(
            'Mapbox access token is missing. Set MAPBOX_ACCESS_TOKEN in backend/.env.'
        )
    return token


def _fetch_mapbox_features(query, limit=1, autocomplete=False, types=None):
    token = get_mapbox_token()
    encoded_query = quote(query.strip(), safe='')
    url = f'{MAPBOX_GEOCODING_URL}/{encoded_query}.json'
    params = {'access_token': token, 'limit': limit}
    if autocomplete:
        params['autocomplete'] = 'true'
    if types:
        params['types'] = types

    try:
        response = requests.get(
            url,
            params=params,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except requests.Timeout as exc:
        raise ExternalAPIError(
            'Location lookup timed out while contacting Mapbox.',
            status_code=504,
        ) from exc
    except requests.RequestException as exc:
        raise ExternalAPIError(
            'Unable to reach Mapbox Geocoding service.',
            status_code=502,
        ) from exc

    if response.status_code in (401, 403):
        raise MapboxConfigError(
            'Mapbox rejected the configured access token. Verify MAPBOX_ACCESS_TOKEN in backend/.env.'
        )

    if response.status_code != 200:
        raise ExternalAPIError(
            f'Mapbox Geocoding service returned HTTP {response.status_code}.',
            status_code=502,
        )

    data = response.json()
    return data.get('features') or []


def search_locations(query, limit=5):
    features = _fetch_mapbox_features(
        query,
        limit=limit,
        autocomplete=True,
        types='place,locality,district,region',
    )
    suggestions = []
    for feature in features:
        center = feature.get('center')
        if not center or len(center) != 2:
            continue
        context_parts = [
            item.get('text')
            for item in (feature.get('context') or [])
            if item.get('text')
        ]
        suggestions.append({
            'id': feature.get('id') or feature.get('place_name'),
            'name': feature.get('text') or feature.get('place_name'),
            'place_name': feature.get('place_name'),
            'context': ', '.join(context_parts),
            'coordinates': [float(center[0]), float(center[1])],
        })
    return suggestions


def geocode_location(query):
    features = _fetch_mapbox_features(query, limit=1, autocomplete=False)
    if not features:
        raise GeocodingError(
            f'Could not find a matching location for "{query}".',
            status_code=404,
        )

    feature = features[0]
    coordinates = feature.get('center')
    if not coordinates or len(coordinates) != 2:
        raise GeocodingError(
            f'Location "{query}" did not return valid coordinates.',
            status_code=502,
        )

    return {
        'query': query,
        'place_name': feature.get('place_name', query),
        'coordinates': [float(coordinates[0]), float(coordinates[1])],
    }
