from django.urls import path
from .views import (
    analyze_routes,
    autocomplete_locations,
    generate_routes,
    health_check,
)

urlpatterns = [
    path('health/', health_check, name='health-check'),
    path('locations/', autocomplete_locations, name='autocomplete-locations'),
    path('routes/', generate_routes, name='generate-routes'),
    path('analyze-routes/', analyze_routes, name='analyze-routes'),
]
