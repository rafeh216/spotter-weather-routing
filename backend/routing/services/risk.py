RISK_ORDER = {
    'low': 1,
    'moderate': 2,
    'high': 3,
    'severe': 4,
    'no_travel': 5,
}

RISK_SCORES = {
    'low': 1,
    'moderate': 2,
    'high': 3,
    'severe': 4,
    'no_travel': 5,
}

RISK_CATEGORIES = ('low', 'moderate', 'high', 'severe', 'no_travel', 'unavailable')


def classify_wind_risk(wind_mph):
    if wind_mph is None:
        return 'unavailable'
    if wind_mph >= 55:
        return 'no_travel'
    if wind_mph >= 45:
        return 'severe'
    if wind_mph >= 35:
        return 'high'
    if wind_mph >= 25:
        return 'moderate'
    return 'low'


def classify_rain_risk(rain_in_hr):
    if rain_in_hr is None:
        return 'unavailable'
    if rain_in_hr > 1.00:
        return 'no_travel'
    if rain_in_hr >= 0.50:
        return 'severe'
    if rain_in_hr >= 0.25:
        return 'high'
    if rain_in_hr >= 0.10:
        return 'moderate'
    return 'low'


def classify_snow_risk(snow_in_hr):
    if snow_in_hr is None:
        return 'unavailable'
    if snow_in_hr > 3.0:
        return 'no_travel'
    if snow_in_hr >= 2.0:
        return 'severe'
    if snow_in_hr >= 1.0:
        return 'high'
    if snow_in_hr >= 0.5:
        return 'moderate'
    return 'low'


def _highest_risk(risks):
    available = [r for r in risks if r in RISK_ORDER]
    if not available:
        return 'unavailable'
    return max(available, key=lambda r: RISK_ORDER[r])


def _classify_weather_metrics(wind_mph, rain_in_hr, snow_in_hr, load_weight_lb):
    wind_risk = classify_wind_risk(wind_mph)
    rain_risk = classify_rain_risk(rain_in_hr)
    snow_risk = classify_snow_risk(snow_in_hr)

    base_risk = _highest_risk([wind_risk, rain_risk, snow_risk])
    if base_risk == 'unavailable':
        return {
            'wind_risk': wind_risk,
            'rain_risk': rain_risk,
            'snow_risk': snow_risk,
            'base_risk_level': 'unavailable',
            'risk_level': 'unavailable',
            'load_override_applied': False,
            'load_override_reason': None,
        }

    final_risk = base_risk
    load_override_applied = False
    load_override_reason = None

    if wind_mph is not None:
        if 45 <= wind_mph < 55 and load_weight_lb > 30000:
            if RISK_ORDER['no_travel'] > RISK_ORDER[final_risk]:
                final_risk = 'no_travel'
                load_override_applied = True
                load_override_reason = (
                    f'Wind {wind_mph} mph (45-54 mph) with load {load_weight_lb:,.0f} lb '
                    '(> 30,000 lb) escalated risk to No Travel.'
                )
        elif 35 <= wind_mph < 45 and load_weight_lb > 40000:
            if RISK_ORDER['severe'] > RISK_ORDER[final_risk]:
                final_risk = 'severe'
                load_override_applied = True
                load_override_reason = (
                    f'Wind {wind_mph} mph (35-44 mph) with load {load_weight_lb:,.0f} lb '
                    '(> 40,000 lb) escalated risk to Severe.'
                )

    return {
        'wind_risk': wind_risk,
        'rain_risk': rain_risk,
        'snow_risk': snow_risk,
        'base_risk_level': base_risk,
        'risk_level': final_risk,
        'load_override_applied': load_override_applied,
        'load_override_reason': load_override_reason,
    }


def _evaluate_forecast_series(series, load_weight_lb):
    evaluated = []
    for entry in series or []:
        if entry.get('weather_status') != 'available':
            evaluated.append({**entry, 'risk_level': 'unavailable'})
            continue
        metrics_risk = _classify_weather_metrics(
            entry.get('wind_speed_mph'),
            entry.get('rain_in_per_hour'),
            entry.get('snowfall_in_per_hour'),
            load_weight_lb,
        )
        evaluated.append({**entry, 'risk_level': metrics_risk['risk_level']})
    return evaluated


def evaluate_checkpoint_risk(checkpoint, load_weight_lb):
    forecast_series = _evaluate_forecast_series(
        checkpoint.get('weather_forecast'), load_weight_lb
    )

    if checkpoint.get('weather_status') != 'available':
        reason = (
            checkpoint.get('weather_unavailable_reason')
            or 'Weather data unavailable; risk cannot be assessed.'
        )
        return {
            **checkpoint,
            'weather_forecast': forecast_series,
            'base_risk_level': 'unavailable',
            'risk_level': 'unavailable',
            'risk_status': 'unavailable',
            'wind_risk': 'unavailable',
            'rain_risk': 'unavailable',
            'snow_risk': 'unavailable',
            'load_override_applied': False,
            'load_override_reason': None,
            'risk_explanation': reason,
        }

    weather = checkpoint.get('weather') or {}
    wind_mph = weather.get('wind_speed_mph')
    rain_in_hr = weather.get('rain_in_per_hour')
    snow_in_hr = weather.get('snowfall_in_per_hour')

    classified = _classify_weather_metrics(
        wind_mph, rain_in_hr, snow_in_hr, load_weight_lb
    )
    if classified['base_risk_level'] == 'unavailable':
        return {
            **checkpoint,
            'weather_forecast': forecast_series,
            'base_risk_level': 'unavailable',
            'risk_level': 'unavailable',
            'risk_status': 'unavailable',
            'wind_risk': classified['wind_risk'],
            'rain_risk': classified['rain_risk'],
            'snow_risk': classified['snow_risk'],
            'load_override_applied': False,
            'load_override_reason': None,
            'risk_explanation': 'All weather measurements are missing for this checkpoint.',
        }

    base_risk = classified['base_risk_level']
    drivers = []
    if classified['wind_risk'] == base_risk:
        drivers.append(f'wind ({wind_mph} mph)')
    if classified['rain_risk'] == base_risk:
        drivers.append(f'rain ({rain_in_hr} in/hr)')
    if classified['snow_risk'] == base_risk:
        drivers.append(f'snow ({snow_in_hr} in/hr)')

    base_label = base_risk.replace('_', ' ').title()
    explanation = f'Base risk {base_label} driven by {", ".join(drivers)}.'
    if classified['load_override_applied'] and classified['load_override_reason']:
        explanation = f'{explanation} {classified["load_override_reason"]}'
    elif wind_mph is not None and wind_mph >= 55:
        explanation = (
            f'{explanation} Wind >= 55 mph requires No Travel for all load weights.'
        )

    return {
        **checkpoint,
        'weather_forecast': forecast_series,
        'base_risk_level': base_risk,
        'risk_level': classified['risk_level'],
        'risk_status': 'available',
        'wind_risk': classified['wind_risk'],
        'rain_risk': classified['rain_risk'],
        'snow_risk': classified['snow_risk'],
        'load_override_applied': classified['load_override_applied'],
        'load_override_reason': classified['load_override_reason'],
        'risk_explanation': explanation,
    }


def _compute_checkpoint_segment_miles(checkpoints):
    count = len(checkpoints)
    if count == 0:
        return []
    if count == 1:
        return [0.0]

    distances = [float(cp['distance_from_origin_miles']) for cp in checkpoints]
    segments = []
    for idx in range(count):
        if idx == 0:
            left = distances[0]
            right = (distances[0] + distances[1]) / 2.0
        elif idx == count - 1:
            left = (distances[idx - 1] + distances[idx]) / 2.0
            right = distances[idx]
        else:
            left = (distances[idx - 1] + distances[idx]) / 2.0
            right = (distances[idx] + distances[idx + 1]) / 2.0
        segments.append(max(0.0, right - left))
    return segments


def aggregate_route_risk(route, load_weight_lb):
    raw_checkpoints = route.get('checkpoints') or []
    evaluated_checkpoints = [
        evaluate_checkpoint_risk(cp, load_weight_lb) for cp in raw_checkpoints
    ]
    segment_miles = _compute_checkpoint_segment_miles(evaluated_checkpoints)

    risk_miles = {cat: 0.0 for cat in RISK_CATEGORIES}
    checkpoint_counts = {cat: 0 for cat in RISK_CATEGORIES}

    weighted_score_sum = 0.0
    covered_distance = 0.0
    highest_available_risk = None

    for cp, seg_mi in zip(evaluated_checkpoints, segment_miles):
        level = cp['risk_level']
        checkpoint_counts[level] = checkpoint_counts.get(level, 0) + 1
        risk_miles[level] = risk_miles.get(level, 0.0) + seg_mi

        if level in RISK_SCORES:
            covered_distance += seg_mi
            weighted_score_sum += seg_mi * RISK_SCORES[level]
            if (
                highest_available_risk is None
                or RISK_ORDER[level] > RISK_ORDER[highest_available_risk]
            ):
                highest_available_risk = level

    total_distance = (
        float(evaluated_checkpoints[-1]['distance_from_origin_miles'])
        if evaluated_checkpoints
        else round(float(route.get('distance_km', 0)) * 0.621371, 2)
    )
    unavailable_distance = risk_miles['unavailable']
    avg_score = (
        round(weighted_score_sum / covered_distance, 2)
        if covered_distance > 0
        else None
    )
    coverage_pct = (
        round((covered_distance / total_distance) * 100, 1)
        if total_distance > 0
        else 0.0
    )

    rounded_risk_miles = {k: round(v, 2) for k, v in risk_miles.items()}

    route['checkpoints'] = evaluated_checkpoints
    route['risk_summary'] = {
        'total_distance_miles': round(total_distance, 2),
        'covered_distance_miles': round(covered_distance, 2),
        'unavailable_distance_miles': round(unavailable_distance, 2),
        'weather_coverage_percent': coverage_pct,
        'risk_miles': rounded_risk_miles,
        'checkpoint_counts': checkpoint_counts,
        'average_risk_score': avg_score,
        'highest_risk_level': highest_available_risk or 'unavailable',
    }
    return route
