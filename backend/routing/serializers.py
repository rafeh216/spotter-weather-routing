from datetime import timedelta, timezone as dt_timezone
from django.utils import timezone as dj_timezone
from rest_framework import serializers

ALLOWED_INTERVALS = (10, 25, 50)


class LocationSelectionSerializer(serializers.Serializer):
    place_name = serializers.CharField(
        required=True,
        allow_blank=False,
        trim_whitespace=True,
        max_length=255,
    )
    coordinates = serializers.ListField(
        child=serializers.FloatField(),
        min_length=2,
        max_length=2,
        required=True,
    )

    def validate_coordinates(self, value):
        lon, lat = value
        if not (-180.0 <= lon <= 180.0) or not (-90.0 <= lat <= 90.0):
            raise serializers.ValidationError(
                'Location coordinates must be valid [longitude, latitude] values.'
            )
        return [float(lon), float(lat)]


class RouteRequestSerializer(serializers.Serializer):
    origin = serializers.CharField(
        required=False,
        allow_blank=False,
        trim_whitespace=True,
        min_length=2,
        max_length=255,
    )
    destination = serializers.CharField(
        required=False,
        allow_blank=False,
        trim_whitespace=True,
        min_length=2,
        max_length=255,
    )
    origin_location = LocationSelectionSerializer(required=False)
    destination_location = LocationSelectionSerializer(required=False)

    def validate(self, attrs):
        origin_loc = attrs.get('origin_location')
        dest_loc = attrs.get('destination_location')
        origin_text = attrs.get('origin')
        dest_text = attrs.get('destination')

        if not origin_loc and not origin_text:
            raise serializers.ValidationError(
                'Please select a starting point from the suggestions.'
            )
        if not dest_loc and not dest_text:
            raise serializers.ValidationError(
                'Please select a destination from the suggestions.'
            )

        if origin_loc and dest_loc:
            if origin_loc['coordinates'] == dest_loc['coordinates']:
                raise serializers.ValidationError(
                    'Starting point and destination must be different locations.'
                )
        elif origin_text and dest_text and origin_text.lower() == dest_text.lower():
            raise serializers.ValidationError(
                'Starting point and destination must be different locations.'
            )

        return attrs


class AnalyzeRoutesRequestSerializer(RouteRequestSerializer):
    departure_datetime = serializers.DateTimeField(required=True)
    checkpoint_interval_miles = serializers.IntegerField(
        required=False,
        default=25,
    )
    load_weight_lb = serializers.FloatField(required=True)

    def validate_departure_datetime(self, value):
        if value.tzinfo is None:
            value = value.replace(tzinfo=dt_timezone.utc)
        if value < dj_timezone.now() - timedelta(minutes=2):
            raise serializers.ValidationError(
                'Departure date and time cannot be in the past.'
            )
        return value

    def validate_checkpoint_interval_miles(self, value):
        if value not in ALLOWED_INTERVALS:
            raise serializers.ValidationError(
                'Checkpoint interval must be 10, 25, or 50 miles.'
            )
        return value

    def validate_load_weight_lb(self, value):
        if value <= 0:
            raise serializers.ValidationError(
                'Load weight must be greater than 0 lb.'
            )
        return value
