def select_recommended_route(routes):
    if not routes:
        return {
            'recommended_route_id': None,
            'recommendation_explanation': 'No routes available to evaluate.',
            'has_complete_weather_coverage': False,
            'any_route_has_no_travel': False,
            'safe_route_available': False,
        }

    any_no_travel = any(
        (r.get('risk_summary', {}).get('checkpoint_counts', {}).get('no_travel', 0) > 0)
        or (r.get('risk_summary', {}).get('risk_miles', {}).get('no_travel', 0) > 0)
        for r in routes
    )

    safe_candidates = []
    for route in routes:
        summary = route.get('risk_summary') or {}
        counts = summary.get('checkpoint_counts') or {}
        miles = summary.get('risk_miles') or {}
        has_no_travel = counts.get('no_travel', 0) > 0 or miles.get('no_travel', 0) > 0
        has_coverage = summary.get('covered_distance_miles', 0) > 0

        if not has_no_travel and has_coverage:
            safe_candidates.append(route)

    if not safe_candidates:
        if any_no_travel:
            return {
                'recommended_route_id': None,
                'recommendation_explanation': (
                    'No route is safe to recommend: all available routes contain '
                    'No Travel conditions.'
                ),
                'has_complete_weather_coverage': False,
                'any_route_has_no_travel': True,
                'safe_route_available': False,
            }

        return {
            'recommended_route_id': None,
            'recommendation_explanation': (
                'Weather forecast data is unavailable across all routes, so a safe '
                'route cannot be confirmed.'
            ),
            'has_complete_weather_coverage': False,
            'any_route_has_no_travel': False,
            'safe_route_available': False,
        }

    def sort_key(route):
        summary = route['risk_summary']
        risk_miles = summary['risk_miles']
        avg_score = summary['average_risk_score']
        return (
            risk_miles.get('severe', 0.0),
            risk_miles.get('high', 0.0),
            avg_score if avg_score is not None else float('inf'),
            route.get('duration_seconds', 0),
            route.get('id', ''),
        )

    best_route = min(safe_candidates, key=sort_key)
    best_summary = best_route['risk_summary']
    has_complete_coverage = best_summary.get('unavailable_distance_miles', 0) == 0

    explanation = (
        f'{best_route["name"]} is recommended with '
        f'{best_summary["risk_miles"]["severe"]} mi Severe risk, '
        f'{best_summary["risk_miles"]["high"]} mi High risk, '
        f'average risk score {best_summary["average_risk_score"]}, '
        f'and {best_route["estimated_travel_time"]} travel time.'
    )

    if any_no_travel:
        explanation += ' Alternative routes with No Travel conditions were disqualified.'

    if not has_complete_coverage:
        explanation += (
            f' Note: weather coverage is incomplete '
            f'({best_summary["unavailable_distance_miles"]} mi unavailable).'
        )

    return {
        'recommended_route_id': best_route['id'],
        'recommendation_explanation': explanation,
        'has_complete_weather_coverage': has_complete_coverage,
        'any_route_has_no_travel': any_no_travel,
        'safe_route_available': True,
    }
