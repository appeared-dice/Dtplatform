from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
import json
import random
from datetime import datetime
from .models import SensorStatus
from temperature_field.models import SensorPoint, WindSensor, TemperatureReading, WindReading
from django.contrib.auth.decorators import login_required


def sensor_management(request):
    """传感器管理主页视图"""
    return render(request, 'sensor_management/index.html')


@login_required
@csrf_exempt
def update_sensor_status(request):
    """更新传感器状态"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            sensor_id = data['sensor_id']
            status = data['status']

            sensor_status, created = SensorStatus.objects.update_or_create(
                sensor_id=sensor_id,
                defaults={'status': status}
            )

            return JsonResponse({
                'success': True,
                'sensor_id': sensor_id,
                'status': status,
                'last_update': sensor_status.last_update.isoformat()
            })
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e)
            }, status=400)

    return JsonResponse({'success': False, 'error': 'Only POST method is allowed'}, status=405)


@login_required
@csrf_exempt
def generate_simulated_data(request):
    """生成模拟传感器数据"""
    if request.method == 'POST':
        try:
            # 获取所有传感器点
            sensor_points = SensorPoint.objects.all()
            wind_sensors = WindSensor.objects.all()

            # 为每个传感器点生成随机温度
            for sensor in sensor_points:
                temperature = random.uniform(20.0, 35.0)  # 假设温度范围在20-35度之间
                TemperatureReading.objects.create(
                    sensor_point=sensor,
                    temperature=temperature
                )

            # 为风速传感器生成随机风速
            for sensor in wind_sensors:
                wind_speed = random.uniform(0.0, 10.0)  # 假设风速范围在0-10m/s之间
                WindReading.objects.create(
                    wind_sensor=sensor,
                    wind_speed=wind_speed
                )

            return JsonResponse({
                'success': True,
                'message': '已生成模拟数据',
                'timestamp': datetime.now().isoformat()
            })
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e)
            }, status=400)

    return JsonResponse({'success': False, 'error': 'Only POST method is allowed'}, status=405)
