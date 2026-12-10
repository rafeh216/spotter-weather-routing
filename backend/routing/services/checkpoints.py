import math

EARTH_RADIUS_MILES = 3958.7613


def haversine_miles(lon1, lat1, lon2, lat2):
    lon1_rad, lat1_rad, lon2_rad, lat2_rad = map(
        math.radians, [lon1, lat1, lon2, lat2]
    )
    dlon = lon2_rad - lon1_rad
    dlat = lat2_rad - lat1_rad
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlon / 2) ** 2
    )
    return 2 * EARTH_RADIUS_MILES * math.asin(math.sqrt(a))


def compute_total_geometry_miles(coordinates):
    total = 0.0
    for idx in range(len(coordinates) - 1):
        lon1, lat1 = coordinates[idx]
        lon2, lat2 = coordinates[idx + 1]
        total += haversine_miles(lon1, lat1, lon2, lat2)
    return total


def generate_route_checkpoints(route_id, geometry, interval_miles=25):
    coordinates = (geometry or {}).get('coordinates') or []
    if not coordinates:
        return []

    total_miles = compute_total_geometry_miles(coordinates)
    checkpoints = []

    start_lon, start_lat = coordinates[0]
    checkpoints.append({
        'checkpoint_id': f'{route_id}-cp-1',
        'sequence': 1,
        'latitude': round(start_lat, 6),
        'longitude': round(start_lon, 6),
        'distance_from_origin_miles': 0.0,
        'distance_to_destination_miles': round(total_miles, 2),
    })

    if len(coordinates) == 1 or total_miles <= 0:
        return checkpoints

    next_target = float(interval_miles)
    cumulative_miles = 0.0
    min_end_gap_miles = 0.25

    for idx in range(len(coordinates) - 1):
        lon1, lat1 = coordinates[idx]
        lon2, lat2 = coordinates[idx + 1]
        seg_miles = haversine_miles(lon1, lat1, lon2, lat2)
        if seg_miles <= 0:
            continue

        seg_end_miles = cumulative_miles + seg_miles
        while next_target <= seg_end_miles and next_target < (total_miles - min_end_gap_miles):
            fraction = (next_target - cumulative_miles) / seg_miles
            interp_lon = lon1 + fraction * (lon2 - lon1)
            interp_lat = lat1 + fraction * (lat2 - lat1)
            seq = len(checkpoints) + 1
            checkpoints.append({
                'checkpoint_id': f'{route_id}-cp-{seq}',
                'sequence': seq,
                'latitude': round(interp_lat, 6),
                'longitude': round(interp_lon, 6),
                'distance_from_origin_miles': round(next_target, 2),
                'distance_to_destination_miles': round(max(0.0, total_miles - next_target), 2),
            })
            next_target += interval_miles

        cumulative_miles = seg_end_miles

    end_lon, end_lat = coordinates[-1]
    seq = len(checkpoints) + 1
    checkpoints.append({
        'checkpoint_id': f'{route_id}-cp-{seq}',
        'sequence': seq,
        'latitude': round(end_lat, 6),
        'longitude': round(end_lon, 6),
        'distance_from_origin_miles': round(total_miles, 2),
        'distance_to_destination_miles': 0.0,
    })

    return checkpoints
