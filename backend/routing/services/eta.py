from datetime import timedelta


def calculate_checkpoint_eta(
    distance_from_origin_miles,
    total_distance_miles,
    total_duration_seconds,
    departure_datetime,
):
    if total_distance_miles > 0:
        ratio = min(1.0, max(0.0, distance_from_origin_miles / total_distance_miles))
        elapsed_seconds = round(ratio * total_duration_seconds)
    else:
        elapsed_seconds = 0

    arrival_dt = departure_datetime + timedelta(seconds=elapsed_seconds)
    return {
        'estimated_arrival_datetime': arrival_dt.isoformat(),
        'minutes_after_departure': round(elapsed_seconds / 60, 1),
    }


def apply_etas_to_checkpoints(checkpoints, total_duration_seconds, departure_datetime):
    if not checkpoints:
        return []

    total_distance_miles = checkpoints[-1]['distance_from_origin_miles']
    enriched = []
    for cp in checkpoints:
        eta = calculate_checkpoint_eta(
            distance_from_origin_miles=cp['distance_from_origin_miles'],
            total_distance_miles=total_distance_miles,
            total_duration_seconds=total_duration_seconds,
            departure_datetime=departure_datetime,
        )
        enriched.append({
            **cp,
            **eta,
        })
    return enriched
