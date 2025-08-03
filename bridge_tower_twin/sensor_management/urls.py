from django.urls import path
from . import views

urlpatterns = [
    path('', views.sensor_management, name='sensor_management'),
    path('api/update_sensor_status/', views.update_sensor_status, name='update_sensor_status'),
    path('api/generate_simulated_data/', views.generate_simulated_data, name='generate_simulated_data'),
]