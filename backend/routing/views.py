from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response
from .serializers import AnalyzeRoutesRequestSerializer, RouteRequestSerializer
from .services.checkpoints import generate_route_checkpoints
from .services.directions import get_driving_routes
from .services.eta import apply_etas_to_checkpoints
from .services.exceptions import RoutingServiceError
from .services.geocoding import geocode_location, search_locations
from .services.recommendation import select_recommended_route
from .services.risk import aggregate_route_risk
from .services.weather import enrich_routes_with_weather


def _resolve_location(validated_data, location_key, text_key):
    selected = validated_data.get(location_key)
    if selected:
        return {
            'query': selected['place_name'],
            'place_name': selected['place_name'],
            'coordinates': selected['coordinates'],
        }
    return geocode_location(validated_data[text_key])


@api_view(['GET'])
def health_check(request):
    return Response({
        'status': 'success',
        'message': 'Spotter Weather Routing API is running',
    })


@api_view(['GET'])
def autocomplete_locations(request):
    query = (request.query_params.get('q') or '').strip()
    if len(query) < 2:
        return Response(
            {
                'status': 'error',
                'message': 'Please enter at least 2 characters to search locations.',
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        suggestions = search_locations(query)
    except RoutingServiceError as exc:
        return Response(
            {
                'status': 'error',
                'message': exc.message,
            },
            status=exc.status_code,
        )

    return Response(
        {
            'status': 'success',
            'query': query,
            'suggestions': suggestions,
        },
        status=status.HTTP_200_OK,
    )


@api_view(['POST'])
def generate_routes(request):
    serializer = RouteRequestSerializer(data=request.data)
    if not serializer.is_valid():
        first_error = next(iter(serializer.errors.values()))[0]
        return Response(
            {
                'status': 'error',
                'message': str(first_error),
                'errors': serializer.errors,
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        origin = _resolve_location(
            serializer.validated_data, 'origin_location', 'origin'
        )
        destination = _resolve_location(
            serializer.validated_data, 'destination_location', 'destination'
        )
        routes = get_driving_routes(
            origin['coordinates'],
            destination['coordinates'],
        )
    except RoutingServiceError as exc:
        return Response(
            {
                'status': 'error',
                'message': exc.message,
            },
            status=exc.status_code,
        )

    return Response(
        {
            'status': 'success',
            'origin': origin,
            'destination': destination,
            'route_count': len(routes),
            'routes': routes,
        },
        status=status.HTTP_200_OK,
    )


@api_view(['POST'])
def analyze_routes(request):
    serializer = AnalyzeRoutesRequestSerializer(data=request.data)
    if not serializer.is_valid():
        first_error = next(iter(serializer.errors.values()))[0]
        return Response(
            {
                'status': 'error',
                'message': str(first_error),
                'errors': serializer.errors,
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    departure_dt = serializer.validated_data['departure_datetime']
    interval_miles = serializer.validated_data['checkpoint_interval_miles']
    load_weight_lb = serializer.validated_data['load_weight_lb']

    try:
        origin = _resolve_location(
            serializer.validated_data, 'origin_location', 'origin'
        )
        destination = _resolve_location(
            serializer.validated_data, 'destination_location', 'destination'
        )
        routes = get_driving_routes(
            origin['coordinates'],
            destination['coordinates'],
        )
    except RoutingServiceError as exc:
        return Response(
            {
                'status': 'error',
                'message': exc.message,
            },
            status=exc.status_code,
        )

    departure_iso = departure_dt.isoformat()
    for route in routes:
        checkpoints = generate_route_checkpoints(
            route_id=route['id'],
            geometry=route['geometry'],
            interval_miles=interval_miles,
        )
        checkpoints_with_eta = apply_etas_to_checkpoints(
            checkpoints=checkpoints,
            total_duration_seconds=route['duration_seconds'],
            departure_datetime=departure_dt,
        )
        route['departure_datetime'] = departure_iso
        route['checkpoint_interval_miles'] = interval_miles
        route['checkpoints'] = checkpoints_with_eta

    enrich_routes_with_weather(routes, departure_dt=departure_dt)
    for route in routes:
        aggregate_route_risk(route, load_weight_lb)

    recommendation = select_recommended_route(routes)

    return Response(
        {
            'status': 'success',
            'origin': origin,
            'destination': destination,
            'departure_datetime': departure_iso,
            'checkpoint_interval_miles': interval_miles,
            'load_weight_lb': load_weight_lb,
            'units': {
                'distance': 'miles',
                'load_weight': 'lb',
                'wind_speed': 'mph',
                'precipitation': 'in/hr',
                'rain': 'in/hr',
                'snowfall': 'in/hr',
            },
            'route_count': len(routes),
            'recommendation': recommendation,
            'routes': routes,
        },
        status=status.HTTP_200_OK,
    )
