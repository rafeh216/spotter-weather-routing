from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
import logging
import math
import time
from django.conf import settings
from django.core.cache import cache
import requests

logger = logging.getLogger(__name__)

DEFAULT_OPEN_METEO_URL = 'https://api.open-meteo.com/v1/forecast'
DEFAULT_WEATHERAPI_URL = 'https://api.weatherapi.com/v1/forecast.json'
WEATHER_TIMEOUT_SECONDS = 20
BATCH_SIZE = 50
WEATHERAPI_MAX_WORKERS = 6
MAX_RETRIES = 1
RETRY_DELAY_SECONDS = 1.0
INTER_BATCH_DELAY_SECONDS = 0.15
CACHE_TTL_SECONDS = 1800
HOURLY_VARIABLES = 'wind_speed_10m,precipitation,rain,snowfall'
FORECAST_HORIZON_HOURS = 48


def _unavailable_weather(reason):
    return {
        'weather_status': 'unavailable',
        'weather_unavailable_reason': reason,
        'weather': {
            'wind_speed_mph': None,
            'precipitation_in_per_hour': None,
            'rain_in_per_hour': None,
            'snowfall_in_per_hour': None,
            'forecast_time': None,
        },
    }


def _convert_wind_to_mph(value, unit):
    if value is None:
        return None
    normalized = (unit or '').lower()
    if normalized in ('mph', 'mp/h'):
        return round(float(value), 2)
    if normalized in ('m/s', 'ms-1'):
        return round(float(value) * 2.23694, 2)
    if normalized in ('kn', 'knots'):
        return round(float(value) * 1.15078, 2)
    return round(float(value) * 0.621371, 2)


def _convert_precip_to_inches(value, unit):
    if value is None:
        return None
    normalized = (unit or '').lower()
    if normalized in ('inch', 'in', 'inches'):
        return round(float(value), 3)
    if normalized == 'cm':
        return round(float(value) / 2.54, 3)
    return round(float(value) / 25.4, 3)


def _nearest_utc_hour(dt):
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    dt_utc = dt.astimezone(timezone.utc)
    return (dt_utc + timedelta(minutes=30)).replace(
        minute=0, second=0, microsecond=0
    )


def _nearest_utc_hour_key(iso_datetime_str):
    rounded = _nearest_utc_hour(datetime.fromisoformat(iso_datetime_str))
    return rounded.strftime('%Y-%m-%dT%H:00'), rounded.isoformat()


def _coord_cache_key(provider, lat, lon, days):
    return f'{provider}:v1:{lat}:{lon}:{days}'


def _get_weather_provider():
    configured = getattr(settings, 'WEATHER_API_PROVIDER', 'weatherapi') or 'weatherapi'
    return configured.strip().lower()


def _get_weather_api_url(provider):
    configured = (getattr(settings, 'WEATHER_API_BASE_URL', '') or '').strip()
    if provider == 'weatherapi':
        if not configured or 'open-meteo.com' in configured:
            return DEFAULT_WEATHERAPI_URL
        return configured
    return configured or DEFAULT_OPEN_METEO_URL


def _get_weather_api_key():
    configured = getattr(settings, 'WEATHER_API_KEY', '') or ''
    return configured.strip()


def _compute_required_forecast_days(routes, departure_dt, max_days=16):
    now_utc = datetime.now(timezone.utc)
    max_target_utc = now_utc

    if departure_dt is not None:
        dep_utc = (
            departure_dt.replace(tzinfo=timezone.utc)
            if departure_dt.tzinfo is None
            else departure_dt.astimezone(timezone.utc)
        )
        max_target_utc = max(
            max_target_utc, dep_utc + timedelta(hours=FORECAST_HORIZON_HOURS)
        )

    for route in routes:
        for cp in route.get('checkpoints', []):
            arrival_iso = cp.get('estimated_arrival_datetime')
            if not arrival_iso:
                continue
            arr_dt = datetime.fromisoformat(arrival_iso)
            arr_utc = (
                arr_dt.replace(tzinfo=timezone.utc)
                if arr_dt.tzinfo is None
                else arr_dt.astimezone(timezone.utc)
            )
            if arr_utc > max_target_utc:
                max_target_utc = arr_utc

    days_needed = math.ceil((max_target_utc - now_utc).total_seconds() / 86400) + 1
    return max(1, min(max_days, days_needed))


def _is_daily_quota_error(response_text):
    lowered = (response_text or '').lower()
    return any(
        marker in lowered
        for marker in ('daily', 'tomorrow', 'limit exceeded', 'quota')
    )


def _normalize_weatherapi_payload(payload):
    forecast_days = ((payload or {}).get('forecast') or {}).get('forecastday') or []
    times = []
    wind_values = []
    precip_values = []
    rain_values = []
    snow_values = []

    for day_item in forecast_days:
        for hour_item in day_item.get('hour') or []:
            epoch = hour_item.get('time_epoch')
            if epoch is not None:
                dt_utc = datetime.fromtimestamp(int(epoch), tz=timezone.utc)
                hour_key = dt_utc.strftime('%Y-%m-%dT%H:00')
            else:
                raw_time = (hour_item.get('time') or '').strip()
                if not raw_time:
                    continue
                hour_key = raw_time.replace(' ', 'T')

            wind_mph = hour_item.get('wind_mph')
            if wind_mph is None and hour_item.get('wind_kph') is not None:
                wind_mph = float(hour_item['wind_kph']) * 0.621371

            precip_in = hour_item.get('precip_in')
            if precip_in is None and hour_item.get('precip_mm') is not None:
                precip_in = float(hour_item['precip_mm']) / 25.4

            condition_text = (
                (hour_item.get('condition') or {}).get('text') or ''
            ).lower()
            is_snow = (
                hour_item.get('will_it_snow') == 1
                or 'snow' in condition_text
                or 'blizzard' in condition_text
                or 'sleet' in condition_text
            )

            if hour_item.get('snow_cm') is not None:
                snow_in = float(hour_item['snow_cm']) / 2.54
                rain_in = precip_in if precip_in is not None else 0.0
            elif precip_in is None:
                snow_in = None
                rain_in = None
            elif is_snow:
                snow_in = float(precip_in)
                rain_in = 0.0
            else:
                rain_in = float(precip_in)
                snow_in = 0.0

            times.append(hour_key)
            wind_values.append(float(wind_mph) if wind_mph is not None else None)
            precip_values.append(float(precip_in) if precip_in is not None else None)
            rain_values.append(float(rain_in) if rain_in is not None else None)
            snow_values.append(float(snow_in) if snow_in is not None else None)

    return {
        'hourly_units': {
            'wind_speed_10m': 'mph',
            'precipitation': 'inch',
            'rain': 'inch',
            'snowfall': 'inch',
        },
        'hourly': {
            'time': times,
            'wind_speed_10m': wind_values,
            'precipitation': precip_values,
            'rain': rain_values,
            'snowfall': snow_values,
        },
    }


def _fetch_weatherapi_point(coord, days, api_url, api_key):
    lat, lon = coord
    try:
        response = requests.get(
            api_url,
            params={
                'key': api_key,
                'q': f'{lat},{lon}',
                'days': days,
                'aqi': 'no',
                'alerts': 'no',
            },
            timeout=WEATHER_TIMEOUT_SECONDS,
        )
    except requests.Timeout:
        logger.warning('WeatherAPI request timed out for (%s, %s)', lat, lon)
        return None, 'Weather service timed out while contacting WeatherAPI.'
    except requests.RequestException as exc:
        logger.warning(
            'WeatherAPI request failed for (%s, %s): %s',
            lat,
            lon,
            type(exc).__name__,
        )
        return None, 'Unable to reach WeatherAPI service.'

    if response.status_code in (401, 403):
        logger.warning('WeatherAPI authentication failed with HTTP %d', response.status_code)
        return None, 'WeatherAPI authentication failed. Verify WEATHER_API_KEY on the server.'

    if response.status_code == 429:
        logger.warning('WeatherAPI HTTP 429 rate/quota limit exceeded')
        return None, 'WeatherAPI request limit exceeded. Weather data is temporarily unavailable.'

    if response.status_code != 200:
        logger.warning('WeatherAPI returned HTTP %d for (%s, %s)', response.status_code, lat, lon)
        return None, f'WeatherAPI service returned HTTP {response.status_code}.'

    try:
        payload = response.json()
    except ValueError:
        logger.warning('WeatherAPI returned invalid JSON for (%s, %s)', lat, lon)
        return None, 'WeatherAPI returned an invalid JSON response.'

    if isinstance(payload, dict) and payload.get('error'):
        err_msg = (payload['error'] or {}).get('message') or 'WeatherAPI rejected the forecast request.'
        logger.warning('WeatherAPI error response: %s', err_msg)
        return None, err_msg

    normalized = _normalize_weatherapi_payload(payload)
    if not normalized['hourly']['time']:
        return None, 'No hourly forecast timestamps were returned by WeatherAPI.'

    return normalized, None


def _fetch_open_meteo_batch(coords_batch, forecast_days=16):
    latitudes = ','.join(str(lat) for lat, _ in coords_batch)
    longitudes = ','.join(str(lon) for _, lon in coords_batch)
    api_url = _get_weather_api_url('open_meteo')
    api_key = _get_weather_api_key()

    params = {
        'latitude': latitudes,
        'longitude': longitudes,
        'hourly': HOURLY_VARIABLES,
        'timezone': 'UTC',
        'forecast_days': forecast_days,
    }
    if api_key:
        params['apikey'] = api_key

    last_error = 'Unable to reach Open-Meteo weather service.'

    for attempt in range(MAX_RETRIES + 1):
        try:
            response = requests.get(
                api_url,
                params=params,
                timeout=WEATHER_TIMEOUT_SECONDS,
            )
        except requests.Timeout:
            last_error = 'Weather service timed out while contacting Open-Meteo.'
            logger.warning(
                'Open-Meteo request timed out (batch_size=%d, attempt=%d/%d)',
                len(coords_batch),
                attempt + 1,
                MAX_RETRIES + 1,
            )
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_DELAY_SECONDS)
                continue
            return None, last_error, False
        except requests.RequestException as exc:
            last_error = 'Unable to reach Open-Meteo weather service.'
            logger.warning(
                'Open-Meteo request failed (batch_size=%d, attempt=%d/%d, error=%s)',
                len(coords_batch),
                attempt + 1,
                MAX_RETRIES + 1,
                type(exc).__name__,
            )
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_DELAY_SECONDS)
                continue
            return None, last_error, False

        if response.status_code == 429:
            body_preview = (response.text or '')[:200]
            if _is_daily_quota_error(body_preview):
                logger.warning(
                    'Open-Meteo daily quota exhausted (batch_size=%d, body=%s)',
                    len(coords_batch),
                    body_preview,
                )
                return (
                    None,
                    'Open-Meteo daily API request limit exceeded. Weather data is temporarily unavailable.',
                    True,
                )

            last_error = 'Open-Meteo weather service is temporarily rate-limited.'
            logger.warning(
                'Open-Meteo HTTP 429 rate limit (batch_size=%d, attempt=%d/%d, body=%s)',
                len(coords_batch),
                attempt + 1,
                MAX_RETRIES + 1,
                body_preview,
            )
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_DELAY_SECONDS)
                continue
            return None, last_error, False

        if response.status_code in (500, 502, 503, 504):
            last_error = f'Open-Meteo weather service returned HTTP {response.status_code}.'
            logger.warning(
                'Open-Meteo HTTP %d (batch_size=%d, attempt=%d/%d, body=%s)',
                response.status_code,
                len(coords_batch),
                attempt + 1,
                MAX_RETRIES + 1,
                (response.text or '')[:200],
            )
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_DELAY_SECONDS)
                continue
            return None, last_error, False

        if response.status_code != 200:
            logger.warning(
                'Open-Meteo HTTP %d (batch_size=%d, body=%s)',
                response.status_code,
                len(coords_batch),
                (response.text or '')[:200],
            )
            return (
                None,
                f'Open-Meteo weather service returned HTTP {response.status_code}.',
                False,
            )

        try:
            payload = response.json()
        except ValueError:
            logger.warning('Open-Meteo returned invalid JSON (batch_size=%d)', len(coords_batch))
            return None, 'Open-Meteo returned an invalid JSON response.', False

        if isinstance(payload, dict) and payload.get('error'):
            reason = payload.get('reason') or 'Open-Meteo rejected the forecast request.'
            logger.warning('Open-Meteo API error: %s', reason)
            return None, reason, False

        if isinstance(payload, dict):
            items = [payload]
        elif isinstance(payload, list):
            items = payload
        else:
            logger.warning('Open-Meteo returned unexpected payload type: %s', type(payload).__name__)
            return None, 'Open-Meteo returned an unexpected response structure.', False

        if len(items) != len(coords_batch):
            logger.warning(
                'Open-Meteo response count mismatch (expected=%d, got=%d)',
                len(coords_batch),
                len(items),
            )
            return None, 'Open-Meteo response count did not match requested coordinates.', False

        return items, None, False

    return None, last_error, False


def _build_hourly_lookup(forecast_item):
    hourly = forecast_item.get('hourly')
    units = forecast_item.get('hourly_units') or {}
    if not isinstance(hourly, dict):
        return None, None, 'Weather response did not include hourly forecast data.'

    times = hourly.get('time') or []
    if not times:
        return None, None, 'No hourly forecast timestamps were returned.'

    time_index = {t: idx for idx, t in enumerate(times)}
    return {'hourly': hourly, 'units': units, 'time_index': time_index}, units, None


def _extract_metrics_at_key(lookup, hour_key):
    idx = lookup['time_index'].get(hour_key)
    if idx is None:
        return None, 'Estimated time is outside the provider available forecast window.'

    hourly = lookup['hourly']
    units = lookup['units']

    wind_values = hourly.get('wind_speed_10m') or []
    precip_values = hourly.get('precipitation') or []
    rain_values = hourly.get('rain') or []
    snow_values = hourly.get('snowfall') or []

    wind_raw = wind_values[idx] if idx < len(wind_values) else None
    precip_raw = precip_values[idx] if idx < len(precip_values) else None
    rain_raw = rain_values[idx] if idx < len(rain_values) else None
    snow_raw = snow_values[idx] if idx < len(snow_values) else None

    if all(v is None for v in (wind_raw, precip_raw, rain_raw, snow_raw)):
        return None, 'Forecast values are missing for the requested hour.'

    return {
        'wind_speed_mph': _convert_wind_to_mph(
            wind_raw, units.get('wind_speed_10m')
        ),
        'precipitation_in_per_hour': _convert_precip_to_inches(
            precip_raw, units.get('precipitation')
        ),
        'rain_in_per_hour': _convert_precip_to_inches(
            rain_raw, units.get('rain')
        ),
        'snowfall_in_per_hour': _convert_precip_to_inches(
            snow_raw, units.get('snowfall')
        ),
    }, None


def _extract_hour_weather(forecast_item, arrival_iso):
    lookup, _, error_reason = _build_hourly_lookup(forecast_item)
    if error_reason:
        return _unavailable_weather(error_reason)

    hour_key, hour_iso = _nearest_utc_hour_key(arrival_iso)
    metrics, extract_error = _extract_metrics_at_key(lookup, hour_key)
    if extract_error:
        return _unavailable_weather(extract_error)

    return {
        'weather_status': 'available',
        'weather_unavailable_reason': None,
        'weather': {
            **metrics,
            'forecast_time': hour_iso,
        },
    }


def _extract_48h_series(forecast_item, departure_dt, error_reason=None):
    if departure_dt.tzinfo is None:
        departure_dt = departure_dt.replace(tzinfo=timezone.utc)

    departure_tz = departure_dt.tzinfo
    base_utc_hour = _nearest_utc_hour(departure_dt)

    lookup = None
    if forecast_item is not None and error_reason is None:
        lookup, _, lookup_err = _build_hourly_lookup(forecast_item)
        if lookup_err:
            error_reason = lookup_err

    series = []
    for offset in range(FORECAST_HORIZON_HOURS + 1):
        target_utc = base_utc_hour + timedelta(hours=offset)
        target_local = target_utc.astimezone(departure_tz)
        hour_key = target_utc.strftime('%Y-%m-%dT%H:00')

        if error_reason or lookup is None:
            series.append({
                'forecast_hour_offset': offset,
                'forecast_time': target_local.isoformat(),
                'weather_status': 'unavailable',
                'weather_unavailable_reason': error_reason or 'Forecast unavailable.',
                'wind_speed_mph': None,
                'precipitation_in_per_hour': None,
                'rain_in_per_hour': None,
                'snowfall_in_per_hour': None,
            })
            continue

        metrics, extract_err = _extract_metrics_at_key(lookup, hour_key)
        if extract_err:
            series.append({
                'forecast_hour_offset': offset,
                'forecast_time': target_local.isoformat(),
                'weather_status': 'unavailable',
                'weather_unavailable_reason': extract_err,
                'wind_speed_mph': None,
                'precipitation_in_per_hour': None,
                'rain_in_per_hour': None,
                'snowfall_in_per_hour': None,
            })
        else:
            series.append({
                'forecast_hour_offset': offset,
                'forecast_time': target_local.isoformat(),
                'weather_status': 'available',
                'weather_unavailable_reason': None,
                **metrics,
            })

    return series


def _populate_weatherapi_cache(uncached_coords, forecast_days, coord_cache, batch_errors):
    api_key = _get_weather_api_key()
    if not api_key or api_key == 'your-weatherapi-key':
        logger.warning('WEATHER_API_KEY is missing for WeatherAPI provider.')
        for key in uncached_coords:
            batch_errors[key] = 'WeatherAPI key is not configured on the server.'
        return

    api_url = _get_weather_api_url('weatherapi')
    with ThreadPoolExecutor(max_workers=WEATHERAPI_MAX_WORKERS) as executor:
        futures = {
            executor.submit(
                _fetch_weatherapi_point, key, forecast_days, api_url, api_key
            ): key
            for key in uncached_coords
        }
        for future in as_completed(futures):
            key = futures[future]
            item, error_reason = future.result()
            if error_reason:
                batch_errors[key] = error_reason
            else:
                coord_cache[key] = item
                cache.set(
                    _coord_cache_key('weatherapi', key[0], key[1], forecast_days),
                    item,
                    timeout=CACHE_TTL_SECONDS,
                )


def _populate_open_meteo_cache(uncached_coords, forecast_days, coord_cache, batch_errors):
    batches = [
        uncached_coords[start:start + BATCH_SIZE]
        for start in range(0, len(uncached_coords), BATCH_SIZE)
    ]

    quota_exhausted_reason = None
    for batch_index, batch in enumerate(batches):
        if quota_exhausted_reason:
            for key in batch:
                batch_errors[key] = quota_exhausted_reason
            continue

        if batch_index > 0:
            time.sleep(INTER_BATCH_DELAY_SECONDS)

        items, error_reason, is_daily_quota = _fetch_open_meteo_batch(
            batch, forecast_days=forecast_days
        )
        if error_reason:
            if is_daily_quota:
                quota_exhausted_reason = error_reason
            for key in batch:
                batch_errors[key] = error_reason
        else:
            for key, item in zip(batch, items):
                coord_cache[key] = item
                cache.set(
                    _coord_cache_key('open_meteo', key[0], key[1], forecast_days),
                    item,
                    timeout=CACHE_TTL_SECONDS,
                )


def enrich_routes_with_weather(routes, departure_dt=None):
    provider = _get_weather_provider()
    max_days = 3 if provider == 'weatherapi' else 16
    forecast_days = _compute_required_forecast_days(
        routes, departure_dt, max_days=max_days
    )

    coord_cache = {}
    uncached_coords = []

    for route in routes:
        for cp in route.get('checkpoints', []):
            key = (round(cp['latitude'], 2), round(cp['longitude'], 2))
            if key in coord_cache:
                continue

            cached_item = cache.get(
                _coord_cache_key(provider, key[0], key[1], forecast_days)
            )
            if cached_item is not None:
                coord_cache[key] = cached_item
            else:
                coord_cache[key] = None
                uncached_coords.append(key)

    batch_errors = {}
    if uncached_coords:
        if provider == 'weatherapi':
            _populate_weatherapi_cache(
                uncached_coords, forecast_days, coord_cache, batch_errors
            )
        else:
            _populate_open_meteo_cache(
                uncached_coords, forecast_days, coord_cache, batch_errors
            )

    for route in routes:
        enriched_checkpoints = []
        for cp in route.get('checkpoints', []):
            key = (round(cp['latitude'], 2), round(cp['longitude'], 2))
            item = coord_cache.get(key)
            err = batch_errors.get(key)

            if err:
                weather_payload = _unavailable_weather(err)
            elif item is None:
                weather_payload = _unavailable_weather(
                    'Weather forecast could not be retrieved for this location.'
                )
            else:
                weather_payload = _extract_hour_weather(
                    item, cp['estimated_arrival_datetime']
                )

            forecast_series = (
                _extract_48h_series(item, departure_dt, error_reason=err)
                if departure_dt is not None
                else []
            )

            enriched_checkpoints.append({
                **cp,
                **weather_payload,
                'weather_forecast': forecast_series,
            })
        route['checkpoints'] = enriched_checkpoints

    return routes
