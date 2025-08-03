from django.shortcuts import render
from django.http import JsonResponse, FileResponse
from django.views.decorators.csrf import csrf_exempt
import json
import numpy as np
from .models import SensorPoint, TemperatureReading, WindReading, TemperatureField
from .ml_model import predictor
from django.contrib.auth.decorators import login_required
import os
from django.conf import settings


@login_required
def home(request):
    """主页视图，展示3D温度场可视化"""
    return render(request, 'temperature_field/home.html')


@login_required
@csrf_exempt
def predict_temperature_field(request):
    """API端点，根据传感器数据和风速预测温度场"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            sensor_data = np.array(data.get('sensor_data', []))
            wind_speed = float(data.get('wind_speed', 0))

            # 验证输入数据
            if len(sensor_data) == 0:
                # 使用模拟数据进行测试
                sensor_data = np.random.uniform(20, 35, 150)
                print("使用模拟传感器数据进行测试")

            # 读取节点坐标数据
            nodes = {}
            all_nodes_coordinates = predictor.get_all_node_coordinates()

            for i, coords in enumerate(all_nodes_coordinates):
                # 节点id从1开始
                node_id = str(i + 1)
                nodes[node_id] = coords.tolist()

            # 使用预测器预测温度场
            temperature_data = {}
            temperature_field = predictor.predict(sensor_data, wind_speed)

            for i in range(len(temperature_field)):
                node_id = str(i + 1)
                temperature_data[node_id] = float(temperature_field[i])

            # 保存温度场数据到数据库（可选）
            field_record = TemperatureField.objects.create(
                field_data=temperature_field.tolist(),
                wind_speed=wind_speed
            )

            # 返回预测结果
            return JsonResponse({
                'success': True,
                'nodes': nodes,
                'temperature_field': temperature_data,
                'timestamp': field_record.timestamp.isoformat(),
                'min_temp': float(np.min(temperature_field)),
                'max_temp': float(np.max(temperature_field)),
                'avg_temp': float(np.mean(temperature_field))
            })
        except Exception as e:
            import traceback
            traceback.print_exc()
            return JsonResponse({
                'success': False,
                'error': str(e)
            }, status=400)

    return JsonResponse({'success': False, 'error': 'Only POST method is allowed'}, status=405)


# 提供模型文件的视图
def get_model_file(request, model_name):
    """提供3D模型文件"""
    # 从静态文件目录获取
    model_path = os.path.join(settings.BASE_DIR, 'static', 'models', f'{model_name}.glb')

    # 如果使用媒体文件，则从媒体目录获取
    # model_path = os.path.join(settings.MEDIA_ROOT, 'models', f'{model_name}.glb')

    if os.path.exists(model_path):
        return FileResponse(open(model_path, 'rb'), content_type='model/gltf-binary')
    return JsonResponse({'error': 'Model not found'}, status=404)


# 专门提供XCJD31模型的视图（可选）
def get_xcjd31_model(request):
    """提供XCJD31模型文件"""
    model_path = os.path.join(settings.BASE_DIR, 'static', 'models', 'XCJD31.glb')

    if os.path.exists(model_path):
        return FileResponse(open(model_path, 'rb'), content_type='model/gltf-binary')
    return JsonResponse({'error': 'XCJD31 model not found'}, status=404)


# 提供温度场数据的视图
def get_temperature_data(request):
    """提供温度场数据"""
    temp_path = os.path.join(settings.BASE_DIR, 'static', 'models', 'temperature_data.json')
    if os.path.exists(temp_path):
        with open(temp_path, 'r') as f:
            import json
            return JsonResponse(json.load(f))
    return JsonResponse({'error': 'Temperature data not found'}, status=404)
