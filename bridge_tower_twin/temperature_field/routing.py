from django.urls import re_path
from . import consumers

websocket_urlpatterns = [
    re_path(r'ws/temperature_field/$', consumers.TemperatureFieldConsumer.as_asgi()),
]