class RoutingServiceError(Exception):
    def __init__(self, message, status_code=500):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class MapboxConfigError(RoutingServiceError):
    def __init__(self, message='Mapbox access token is not configured on the server.'):
        super().__init__(message, status_code=500)


class GeocodingError(RoutingServiceError):
    def __init__(self, message, status_code=404):
        super().__init__(message, status_code=status_code)


class DirectionsError(RoutingServiceError):
    def __init__(self, message, status_code=404):
        super().__init__(message, status_code=status_code)


class ExternalAPIError(RoutingServiceError):
    def __init__(self, message, status_code=502):
        super().__init__(message, status_code=status_code)
