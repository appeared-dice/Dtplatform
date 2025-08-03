from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('api/predict_temperature_field/', views.predict_temperature_field, name='predict_temperature_field'),
    path('models/<str:model_name>/', views.get_model_file, name='get_model'),
    path('temperature-data/', views.get_temperature_data, name='get_temperature'),
    # 专门为XCJD31模型提供的路径（可选）
    path('models/xcjd31/', views.get_xcjd31_model, name='get_xcjd31_model'),
]
