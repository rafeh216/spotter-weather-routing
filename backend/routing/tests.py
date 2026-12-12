from datetime import datetime, timedelta, timezone
from unittest.mock import Mock, patch
from django.core.cache import cache
from django.test import SimpleTestCase, override_settings
from routing.serializers import AnalyzeRoutesRequestSerializer, RouteRequestSerializer
from routing.services.recommendation import select_recommended_route
from routing.services.risk import (
    aggregate_route_risk,
    classify_rain_risk,
    classify_snow_risk,
    classify_wind_risk,
    evaluate_checkpoint_risk,
)
from routing.services.weather import _extract_48h_series, enrich_routes_with_weather


def make_checkpoint(
    seq,
    dist_mi,
    wind=10.0,
    rain=0.0,
    snow=0.0,
    weather_status='available',
    reason=None,
):
    return {
        'checkpoint_id': f'route-1-cp-{seq}',
        'sequence': seq,
        'latitude': 33.0,
        'longitude': 73.0,
        'distance_from_origin_miles': dist_mi,
        'distance_to_destination_miles': max(0.0, 55.0 - dist_mi),
        'estimated_arrival_datetime': '2026-12-11T08:00:00+05:00',
        'minutes_after_departure': 0.0,
        'weather_status': weather_status,
        'weather_unavailable_reason': reason,
        'weather': {
            'wind_speed_mph': wind if weather_status == 'available' else None,
            'precipitation_in_per_hour': rain if weather_status == 'available' else None,
            'rain_in_per_hour': rain if weather_status == 'available' else None,
            'snowfall_in_per_hour': snow if weather_status == 'available' else None,
            'forecast_time': '2026-12-11T03:00:00+00:00' if weather_status == 'available' else None,
        },
    }


class WeatherThresholdTests(SimpleTestCase):
    def test_wind_thresholds(self):
        self.assertEqual(classify_wind_risk(24.9), 'low')
        self.assertEqual(classify_wind_risk(25.0), 'moderate')
        self.assertEqual(classify_wind_risk(34.9), 'moderate')
        self.assertEqual(classify_wind_risk(35.0), 'high')
        self.assertEqual(classify_wind_risk(44.9), 'high')
        self.assertEqual(classify_wind_risk(45.0), 'severe')
        self.assertEqual(classify_wind_risk(54.9), 'severe')
        self.assertEqual(classify_wind_risk(55.0), 'no_travel')

    def test_rain_thresholds(self):
        self.assertEqual(classify_rain_risk(0.09), 'low')
        self.assertEqual(classify_rain_risk(0.10), 'moderate')
        self.assertEqual(classify_rain_risk(0.24), 'moderate')
        self.assertEqual(classify_rain_risk(0.25), 'high')
        self.assertEqual(classify_rain_risk(0.49), 'high')
        self.assertEqual(classify_rain_risk(0.50), 'severe')
        self.assertEqual(classify_rain_risk(1.00), 'severe')
        self.assertEqual(classify_rain_risk(1.01), 'no_travel')

    def test_snow_thresholds(self):
        self.assertEqual(classify_snow_risk(0.49), 'low')
        self.assertEqual(classify_snow_risk(0.50), 'moderate')
        self.assertEqual(classify_snow_risk(0.99), 'moderate')
        self.assertEqual(classify_snow_risk(1.00), 'high')
        self.assertEqual(classify_snow_risk(1.99), 'high')
        self.assertEqual(classify_snow_risk(2.00), 'severe')
        self.assertEqual(classify_snow_risk(3.00), 'severe')
        self.assertEqual(classify_snow_risk(3.01), 'no_travel')


class LoadOverrideAndCombinedRiskTests(SimpleTestCase):
    def test_combined_risk_selects_highest(self):
        cp = make_checkpoint(1, 0.0, wind=15.0, rain=0.30, snow=0.10)
        result = evaluate_checkpoint_risk(cp, load_weight_lb=20000)
        self.assertEqual(result['base_risk_level'], 'high')
        self.assertEqual(result['risk_level'], 'high')
        self.assertFalse(result['load_override_applied'])

    def test_wind_55_no_travel_any_load(self):
        cp = make_checkpoint(1, 0.0, wind=55.0)
        result = evaluate_checkpoint_risk(cp, load_weight_lb=5000)
        self.assertEqual(result['risk_level'], 'no_travel')

    def test_wind_45_to_54_override_strictly_above_30000(self):
        cp = make_checkpoint(1, 0.0, wind=48.0)
        exact = evaluate_checkpoint_risk(cp, load_weight_lb=30000)
        self.assertEqual(exact['risk_level'], 'severe')
        self.assertFalse(exact['load_override_applied'])

        above = evaluate_checkpoint_risk(cp, load_weight_lb=30001)
        self.assertEqual(above['risk_level'], 'no_travel')
        self.assertTrue(above['load_override_applied'])
        self.assertIn('30,000 lb', above['load_override_reason'])

    def test_wind_35_to_44_override_strictly_above_40000(self):
        cp = make_checkpoint(1, 0.0, wind=38.0)
        exact = evaluate_checkpoint_risk(cp, load_weight_lb=40000)
        self.assertEqual(exact['risk_level'], 'high')
        self.assertFalse(exact['load_override_applied'])

        above = evaluate_checkpoint_risk(cp, load_weight_lb=40001)
        self.assertEqual(above['risk_level'], 'severe')
        self.assertTrue(above['load_override_applied'])
        self.assertIn('40,000 lb', above['load_override_reason'])

    def test_load_override_never_reduces_higher_base_risk(self):
        cp = make_checkpoint(1, 0.0, wind=38.0, rain=1.20)
        result = evaluate_checkpoint_risk(cp, load_weight_lb=45000)
        self.assertEqual(result['base_risk_level'], 'no_travel')
        self.assertEqual(result['risk_level'], 'no_travel')
        self.assertFalse(result['load_override_applied'])

    def test_unavailable_weather_never_low(self):
        cp = make_checkpoint(
            1,
            0.0,
            weather_status='unavailable',
            reason='Outside forecast horizon.',
        )
        result = evaluate_checkpoint_risk(cp, load_weight_lb=35000)
        self.assertEqual(result['risk_status'], 'unavailable')
        self.assertEqual(result['risk_level'], 'unavailable')
        self.assertEqual(result['base_risk_level'], 'unavailable')


class RouteAggregationTests(SimpleTestCase):
    def test_aggregation_with_non_uniform_final_segment_and_unavailable(self):
        route = {
            'id': 'route-1',
            'name': 'Route 1',
            'distance_km': 88.5,
            'duration_seconds': 3600,
            'estimated_travel_time': '1h',
            'checkpoints': [
                make_checkpoint(1, 0.0, wind=10.0),    # seg [0, 12.5] = 12.5 mi (low=1)
                make_checkpoint(2, 25.0, wind=36.0),   # seg [12.5, 37.5] = 25.0 mi (high=3)
                make_checkpoint(3, 50.0, wind=46.0),   # seg [37.5, 52.5] = 15.0 mi (severe=4)
                make_checkpoint(4, 55.0, weather_status='unavailable', reason='Missing'),  # seg [52.5, 55.0] = 2.5 mi
            ],
        }
        aggregated = aggregate_route_risk(route, load_weight_lb=25000)
        summary = aggregated['risk_summary']

        self.assertEqual(summary['total_distance_miles'], 55.0)
        self.assertEqual(summary['risk_miles']['low'], 12.5)
        self.assertEqual(summary['risk_miles']['high'], 25.0)
        self.assertEqual(summary['risk_miles']['severe'], 15.0)
        self.assertEqual(summary['risk_miles']['unavailable'], 2.5)
        self.assertEqual(summary['covered_distance_miles'], 52.5)
        self.assertEqual(summary['unavailable_distance_miles'], 2.5)
        expected_avg = round((12.5 * 1 + 25.0 * 3 + 15.0 * 4) / 52.5, 2)
        self.assertEqual(summary['average_risk_score'], expected_avg)
        self.assertEqual(summary['highest_risk_level'], 'severe')


class RecommendationTests(SimpleTestCase):
    def _route(
        self,
        route_id,
        severe=0.0,
        high=0.0,
        no_travel=0.0,
        avg=1.0,
        duration=3600,
        covered=100.0,
        unavailable=0.0,
    ):
        return {
            'id': route_id,
            'name': route_id.replace('-', ' ').title(),
            'duration_seconds': duration,
            'estimated_travel_time': '1h',
            'risk_summary': {
                'covered_distance_miles': covered,
                'unavailable_distance_miles': unavailable,
                'average_risk_score': avg,
                'risk_miles': {
                    'low': max(0.0, covered - severe - high - no_travel),
                    'moderate': 0.0,
                    'high': high,
                    'severe': severe,
                    'no_travel': no_travel,
                    'unavailable': unavailable,
                },
                'checkpoint_counts': {
                    'low': 1 if covered > 0 else 0,
                    'moderate': 0,
                    'high': 1 if high > 0 else 0,
                    'severe': 1 if severe > 0 else 0,
                    'no_travel': 1 if no_travel > 0 else 0,
                    'unavailable': 1 if unavailable > 0 else 0,
                },
            },
        }

    def test_priority_fewest_severe_then_high_then_avg_then_duration(self):
        r1 = self._route('route-1', severe=10.0, high=0.0, avg=1.5, duration=3000)
        r2 = self._route('route-2', severe=0.0, high=20.0, avg=2.0, duration=4000)
        rec = select_recommended_route([r1, r2])
        self.assertEqual(rec['recommended_route_id'], 'route-2')

        r3 = self._route('route-3', severe=0.0, high=5.0, avg=2.5, duration=5000)
        rec2 = select_recommended_route([r2, r3])
        self.assertEqual(rec2['recommended_route_id'], 'route-3')

        r4 = self._route('route-4', severe=0.0, high=5.0, avg=1.5, duration=6000)
        rec3 = select_recommended_route([r3, r4])
        self.assertEqual(rec3['recommended_route_id'], 'route-4')

        r5 = self._route('route-5', severe=0.0, high=5.0, avg=1.5, duration=4500)
        rec4 = select_recommended_route([r4, r5])
        self.assertEqual(rec4['recommended_route_id'], 'route-5')

    def test_no_travel_disqualified(self):
        r1 = self._route('route-1', severe=0.0, high=0.0, no_travel=5.0, avg=1.1, duration=1000)
        r2 = self._route('route-2', severe=20.0, high=10.0, no_travel=0.0, avg=3.0, duration=5000)
        rec = select_recommended_route([r1, r2])
        self.assertEqual(rec['recommended_route_id'], 'route-2')
        self.assertTrue(rec['any_route_has_no_travel'])
        self.assertTrue(rec['safe_route_available'])

    def test_all_routes_unsafe(self):
        r1 = self._route('route-1', no_travel=10.0)
        r2 = self._route('route-2', no_travel=5.0)
        rec = select_recommended_route([r1, r2])
        self.assertIsNone(rec['recommended_route_id'])
        self.assertFalse(rec['safe_route_available'])
        self.assertTrue(rec['any_route_has_no_travel'])

    def test_all_routes_unavailable(self):
        r1 = self._route('route-1', covered=0.0, unavailable=100.0, avg=None)
        rec = select_recommended_route([r1])
        self.assertIsNone(rec['recommended_route_id'])
        self.assertFalse(rec['safe_route_available'])
        self.assertFalse(rec['has_complete_weather_coverage'])


class SerializerValidationTests(SimpleTestCase):
    def test_load_weight_must_be_positive(self):
        future_dep = (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat()
        base = {
            'origin': 'Islamabad, Pakistan',
            'destination': 'Lahore, Pakistan',
            'departure_datetime': future_dep,
            'checkpoint_interval_miles': 25,
        }
        s_zero = AnalyzeRoutesRequestSerializer(data={**base, 'load_weight_lb': 0})
        self.assertFalse(s_zero.is_valid())

        s_neg = AnalyzeRoutesRequestSerializer(data={**base, 'load_weight_lb': -500})
        self.assertFalse(s_neg.is_valid())

        s_ok = AnalyzeRoutesRequestSerializer(data={**base, 'load_weight_lb': 35000})
        self.assertTrue(s_ok.is_valid())

    def test_past_departure_datetime_rejected(self):
        past_dep = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
        s_past = AnalyzeRoutesRequestSerializer(data={
            'origin': 'Islamabad, Pakistan',
            'destination': 'Lahore, Pakistan',
            'departure_datetime': past_dep,
            'checkpoint_interval_miles': 25,
            'load_weight_lb': 35000,
        })
        self.assertFalse(s_past.is_valid())
        self.assertIn('departure_datetime', s_past.errors)

    def test_structured_location_validation(self):
        valid = RouteRequestSerializer(data={
            'origin_location': {
                'place_name': 'Islamabad, Pakistan',
                'coordinates': [73.0479, 33.6844],
            },
            'destination_location': {
                'place_name': 'Lahore, Pakistan',
                'coordinates': [74.3587, 31.5204],
            },
        })
        self.assertTrue(valid.is_valid())

        bad_coords = RouteRequestSerializer(data={
            'origin_location': {
                'place_name': 'Invalid',
                'coordinates': [250.0, 33.6844],
            },
            'destination_location': {
                'place_name': 'Lahore, Pakistan',
                'coordinates': [74.3587, 31.5204],
            },
        })
        self.assertFalse(bad_coords.is_valid())

        same_coords = RouteRequestSerializer(data={
            'origin_location': {
                'place_name': 'Islamabad, Pakistan',
                'coordinates': [73.0479, 33.6844],
            },
            'destination_location': {
                'place_name': 'Islamabad, Pakistan',
                'coordinates': [73.0479, 33.6844],
            },
        })
        self.assertFalse(same_coords.is_valid())


class ForecastSeriesTests(SimpleTestCase):
    def test_extract_48h_series_and_unavailable_hours(self):
        dep_tz = timezone(timedelta(hours=5))
        dep_dt = datetime(2026, 12, 11, 8, 0, tzinfo=dep_tz)

        forecast_item = {
            'hourly_units': {
                'wind_speed_10m': 'km/h',
                'precipitation': 'mm',
                'rain': 'mm',
                'snowfall': 'cm',
            },
            'hourly': {
                'time': ['2026-12-11T03:00', '2026-12-11T04:00'],
                'wind_speed_10m': [16.0934, 72.4205],  # ~10 mph, ~45 mph
                'precipitation': [0.0, 2.54],
                'rain': [0.0, 2.54],
                'snowfall': [0.0, 0.0],
            },
        }
        series = _extract_48h_series(forecast_item, dep_dt)
        self.assertEqual(len(series), 49)
        self.assertEqual(series[0]['forecast_hour_offset'], 0)
        self.assertEqual(series[0]['weather_status'], 'available')
        self.assertEqual(series[1]['weather_status'], 'available')
        self.assertEqual(series[2]['weather_status'], 'unavailable')
        self.assertIsNone(series[2]['wind_speed_mph'])
        self.assertTrue(series[0]['forecast_time'].endswith('+05:00'))

        cp = make_checkpoint(1, 0.0, wind=10.0)
        cp['weather_forecast'] = series
        evaluated = evaluate_checkpoint_risk(cp, load_weight_lb=35000)
        self.assertEqual(evaluated['risk_level'], 'low')
        self.assertEqual(evaluated['weather_forecast'][0]['risk_level'], 'low')
        self.assertEqual(evaluated['weather_forecast'][1]['risk_level'], 'no_travel')
        self.assertEqual(evaluated['weather_forecast'][2]['risk_level'], 'unavailable')


@override_settings(WEATHER_API_PROVIDER='open_meteo')
class WeatherBatchingTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    def _make_sample_route(self, route_id, count, dep_dt, lat_step=0.05):
        cps = []
        for i in range(count):
            eta = dep_dt + timedelta(minutes=i * 15)
            cps.append({
                'checkpoint_id': f'{route_id}-cp-{i + 1}',
                'sequence': i + 1,
                'latitude': round(39.0 + i * lat_step, 4),
                'longitude': round(-82.0 + i * lat_step, 4),
                'distance_from_origin_miles': float(i * 10),
                'distance_to_destination_miles': float((count - 1 - i) * 10),
                'estimated_arrival_datetime': eta.isoformat(),
                'minutes_after_departure': float(i * 15),
            })
        return {'id': route_id, 'name': route_id, 'checkpoints': cps}

    def _mock_open_meteo_response(self, count, status_code=200, body_text=''):
        resp = Mock()
        resp.status_code = status_code
        resp.text = body_text or ('rate limited' if status_code != 200 else '')
        if status_code == 200:
            now_hour = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
            times = [(now_hour + timedelta(hours=h)).strftime('%Y-%m-%dT%H:00') for h in range(120)]
            item = {
                'hourly_units': {
                    'wind_speed_10m': 'km/h',
                    'precipitation': 'mm',
                    'rain': 'mm',
                    'snowfall': 'cm',
                },
                'hourly': {
                    'time': times,
                    'wind_speed_10m': [20.0] * len(times),
                    'precipitation': [0.0] * len(times),
                    'rain': [0.0] * len(times),
                    'snowfall': [0.0] * len(times),
                },
            }
            resp.json.return_value = item if count == 1 else [item] * count
        return resp

    @patch('routing.services.weather.time.sleep')
    @patch('routing.services.weather.requests.get')
    def test_more_than_50_checkpoints_and_partial_batch_failure(self, mock_get, mock_sleep):
        dep_dt = datetime.now(timezone.utc) + timedelta(hours=2)
        route = self._make_sample_route('route-1', 55, dep_dt)

        def side_effect(url, params=None, timeout=None):
            lat_count = len(params['latitude'].split(','))
            if mock_get.call_count == 1:
                return self._mock_open_meteo_response(lat_count, status_code=200)
            return self._mock_open_meteo_response(lat_count, status_code=503)

        mock_get.side_effect = side_effect
        enrich_routes_with_weather([route], departure_dt=dep_dt)

        cps = route['checkpoints']
        self.assertEqual(len(cps), 55)
        self.assertEqual(cps[0]['weather_status'], 'available')
        self.assertEqual(cps[49]['weather_status'], 'available')
        self.assertEqual(cps[50]['weather_status'], 'unavailable')
        self.assertIn('503', cps[50]['weather_unavailable_reason'])

    @patch('routing.services.weather.time.sleep')
    @patch('routing.services.weather.requests.get')
    def test_daily_quota_429_does_not_retry_and_skips_remaining_batches(self, mock_get, mock_sleep):
        dep_dt = datetime.now(timezone.utc) + timedelta(hours=2)
        route = self._make_sample_route('route-1', 60, dep_dt)

        mock_get.return_value = self._mock_open_meteo_response(
            50,
            status_code=429,
            body_text='{"error":true,"reason":"Daily API request limit exceeded. Please try again tomorrow."}',
        )
        enrich_routes_with_weather([route], departure_dt=dep_dt)

        self.assertEqual(mock_get.call_count, 1)
        for cp in route['checkpoints']:
            self.assertEqual(cp['weather_status'], 'unavailable')
            self.assertIn('daily API request limit exceeded', cp['weather_unavailable_reason'])

    @patch('routing.services.weather.time.sleep')
    @patch('routing.services.weather.requests.get')
    def test_transient_429_retries_and_recovers(self, mock_get, mock_sleep):
        dep_dt = datetime.now(timezone.utc) + timedelta(hours=2)
        route = self._make_sample_route('route-1', 5, dep_dt)

        mock_get.side_effect = [
            self._mock_open_meteo_response(5, status_code=429, body_text='Minutely limit'),
            self._mock_open_meteo_response(5, status_code=200),
        ]
        enrich_routes_with_weather([route], departure_dt=dep_dt)
        self.assertTrue(all(cp['weather_status'] == 'available' for cp in route['checkpoints']))

    @patch('routing.services.weather.time.sleep')
    @patch('routing.services.weather.requests.get')
    def test_repeated_route_requests_use_cache_and_deduplicate(self, mock_get, mock_sleep):
        dep_dt = datetime.now(timezone.utc) + timedelta(hours=2)
        r1 = self._make_sample_route('route-1', 4, dep_dt)
        r2 = self._make_sample_route('route-2', 4, dep_dt)

        mock_get.return_value = self._mock_open_meteo_response(4, status_code=200)
        enrich_routes_with_weather([r1, r2], departure_dt=dep_dt)
        self.assertEqual(mock_get.call_count, 1)

        r1_repeat = self._make_sample_route('route-1', 4, dep_dt)
        enrich_routes_with_weather([r1_repeat], departure_dt=dep_dt)
        self.assertEqual(mock_get.call_count, 1)
        self.assertTrue(all(cp['weather_status'] == 'available' for cp in r1_repeat['checkpoints']))

    @patch('routing.services.weather.time.sleep')
    @patch('routing.services.weather.requests.get')
    def test_complete_api_failure_marks_all_unavailable(self, mock_get, mock_sleep):
        dep_dt = datetime.now(timezone.utc) + timedelta(hours=2)
        routes = [
            self._make_sample_route('route-1', 10, dep_dt),
            self._make_sample_route('route-2', 10, dep_dt),
        ]
        mock_get.return_value = self._mock_open_meteo_response(10, status_code=502)
        enrich_routes_with_weather(routes, departure_dt=dep_dt)

        for r in routes:
            for cp in r['checkpoints']:
                self.assertEqual(cp['weather_status'], 'unavailable')
                self.assertIsNone(cp['weather']['wind_speed_mph'])

    @patch('routing.services.weather.requests.get')
    def test_default_and_custom_weather_api_settings(self, mock_get):
        dep_dt = datetime.now(timezone.utc) + timedelta(hours=2)
        route = self._make_sample_route('route-1', 2, dep_dt)
        mock_get.return_value = self._mock_open_meteo_response(2, status_code=200)

        with override_settings(
            WEATHER_API_BASE_URL='https://api.open-meteo.com/v1/forecast',
            WEATHER_API_KEY='',
        ):
            enrich_routes_with_weather([route], departure_dt=dep_dt)
            called_url, called_kwargs = mock_get.call_args[0][0], mock_get.call_args[1]
            self.assertEqual(called_url, 'https://api.open-meteo.com/v1/forecast')
            self.assertNotIn('apikey', called_kwargs['params'])

        cache.clear()
        route2 = self._make_sample_route('route-1', 2, dep_dt)
        with override_settings(
            WEATHER_API_BASE_URL='https://customer-api.open-meteo.com/v1/forecast',
            WEATHER_API_KEY='test-open-meteo-key',
        ):
            enrich_routes_with_weather([route2], departure_dt=dep_dt)
            called_url, called_kwargs = mock_get.call_args[0][0], mock_get.call_args[1]
            self.assertEqual(called_url, 'https://customer-api.open-meteo.com/v1/forecast')
            self.assertEqual(called_kwargs['params']['apikey'], 'test-open-meteo-key')


@override_settings(
    WEATHER_API_PROVIDER='weatherapi',
    WEATHER_API_BASE_URL='https://api.weatherapi.com/v1/forecast.json',
    WEATHER_API_KEY='test-weatherapi-key',
)
class WeatherAPITests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    def _make_route(self, route_id, coords_list, dep_dt):
        cps = []
        for idx, (lat, lon) in enumerate(coords_list):
            eta = dep_dt + timedelta(hours=idx)
            cps.append({
                'checkpoint_id': f'{route_id}-cp-{idx + 1}',
                'sequence': idx + 1,
                'latitude': lat,
                'longitude': lon,
                'distance_from_origin_miles': float(idx * 25),
                'distance_to_destination_miles': float((len(coords_list) - 1 - idx) * 25),
                'estimated_arrival_datetime': eta.isoformat(),
                'minutes_after_departure': float(idx * 60),
            })
        return {'id': route_id, 'name': route_id, 'checkpoints': cps}

    def _weatherapi_payload(self, base_hour_utc, hours_count=72, use_metric=False, snow=False):
        hours = []
        for h in range(hours_count):
            dt = base_hour_utc + timedelta(hours=h)
            entry = {
                'time_epoch': int(dt.timestamp()),
                'time': dt.strftime('%Y-%m-%d %H:%M'),
                'will_it_rain': 0 if snow else 1,
                'will_it_snow': 1 if snow else 0,
                'condition': {'text': 'Light snow' if snow else 'Light rain'},
            }
            if use_metric:
                entry['wind_kph'] = 32.1869  # ~20 mph
                entry['precip_mm'] = 2.54    # 0.1 in/hr
                if snow:
                    entry['snow_cm'] = 2.54  # 1.0 in/hr
            else:
                entry['wind_mph'] = 22.5
                entry['precip_in'] = 0.25
            hours.append(entry)
        return {'forecast': {'forecastday': [{'date': base_hour_utc.strftime('%Y-%m-%d'), 'hour': hours}]}}

    @patch('routing.services.weather.requests.get')
    def test_weatherapi_success_dedup_and_caching(self, mock_get):
        base_hour = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
        dep_dt = base_hour + timedelta(hours=1)
        r1 = self._make_route('route-1', [(33.68, 73.05), (32.50, 73.80)], dep_dt)
        r2 = self._make_route('route-2', [(33.68, 73.05), (31.52, 74.36)], dep_dt)

        resp = Mock()
        resp.status_code = 200
        resp.json.return_value = self._weatherapi_payload(base_hour)
        mock_get.return_value = resp

        enrich_routes_with_weather([r1, r2], departure_dt=dep_dt)
        self.assertEqual(mock_get.call_count, 3)

        for route in (r1, r2):
            for cp in route['checkpoints']:
                self.assertEqual(cp['weather_status'], 'available')
                self.assertEqual(cp['weather']['wind_speed_mph'], 22.5)
                self.assertEqual(cp['weather']['rain_in_per_hour'], 0.25)
                self.assertEqual(cp['weather']['snowfall_in_per_hour'], 0.0)
                self.assertEqual(len(cp['weather_forecast']), 49)

        # Second call reuses FileBasedCache with zero additional HTTP calls
        r1_again = self._make_route('route-1', [(33.68, 73.05), (32.50, 73.80)], dep_dt)
        enrich_routes_with_weather([r1_again], departure_dt=dep_dt)
        self.assertEqual(mock_get.call_count, 3)

    @patch('routing.services.weather.requests.get')
    def test_weatherapi_missing_api_key(self, mock_get):
        dep_dt = datetime.now(timezone.utc) + timedelta(hours=1)
        route = self._make_route('route-1', [(33.68, 73.05)], dep_dt)

        with override_settings(WEATHER_API_KEY=''):
            enrich_routes_with_weather([route], departure_dt=dep_dt)

        mock_get.assert_not_called()
        cp = route['checkpoints'][0]
        self.assertEqual(cp['weather_status'], 'unavailable')
        self.assertIn('WeatherAPI', cp['weather_unavailable_reason'])
        self.assertIsNone(cp['weather']['wind_speed_mph'])

    @patch('routing.services.weather.requests.get')
    def test_weatherapi_metric_unit_conversions_and_snow(self, mock_get):
        base_hour = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
        dep_dt = base_hour + timedelta(hours=1)
        route = self._make_route('route-1', [(33.68, 73.05)], dep_dt)

        resp = Mock()
        resp.status_code = 200
        resp.json.return_value = self._weatherapi_payload(base_hour, use_metric=True, snow=True)
        mock_get.return_value = resp

        enrich_routes_with_weather([route], departure_dt=dep_dt)
        cp = route['checkpoints'][0]
        self.assertEqual(cp['weather_status'], 'available')
        self.assertAlmostEqual(cp['weather']['wind_speed_mph'], 20.0, places=1)
        self.assertEqual(cp['weather']['snowfall_in_per_hour'], 1.0)

    @patch('routing.services.weather.requests.get')
    def test_weatherapi_partial_http_failure_and_unavailable_hour(self, mock_get):
        base_hour = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
        dep_dt = base_hour
        route = self._make_route('route-1', [(33.68, 73.05), (31.52, 74.36)], dep_dt)
        route['checkpoints'][0]['estimated_arrival_datetime'] = (base_hour + timedelta(hours=2)).isoformat()

        def side_effect(url, params=None, timeout=None):
            r = Mock()
            if params['q'].startswith('33.68'):
                r.status_code = 200
                r.json.return_value = self._weatherapi_payload(base_hour, hours_count=2)
            else:
                r.status_code = 500
            return r

        mock_get.side_effect = side_effect
        enrich_routes_with_weather([route], departure_dt=dep_dt)

        # First coordinate succeeded for hours 0-1, but ETA is hour 2 (outside returned window)
        self.assertEqual(route['checkpoints'][0]['weather_status'], 'unavailable')
        self.assertEqual(route['checkpoints'][0]['weather_forecast'][0]['weather_status'], 'available')
        # Second coordinate failed with HTTP 500
        self.assertEqual(route['checkpoints'][1]['weather_status'], 'unavailable')
        self.assertIn('500', route['checkpoints'][1]['weather_unavailable_reason'])
