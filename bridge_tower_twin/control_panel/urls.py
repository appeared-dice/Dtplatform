from django.urls import path
from . import views

urlpatterns = [
    path('', views.control_panel, name='control_panel'),
    path('api/get_temperature_data/', views.get_temperature_data, name='get_temperature_data'),
    path('api/export_temperature_data/', views.export_temperature_data, name='export_temperature_data'),
]