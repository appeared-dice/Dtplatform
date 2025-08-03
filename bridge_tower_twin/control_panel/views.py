from django.shortcuts import render
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
import json
from datetime import datetime, timedelta
import pandas as pd
from temperature_field.models import TemperatureField, TemperatureReading, WindReading
from django.contrib.auth.decorators import login_required


def control_panel(request):
    """控制台主页视图"""
    return render(request, 'control_panel/index.html')


@login_required
@csrf_exempt
def get_temperature_data(request):
    """获取特定时间段的温度数据"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            start_date = datetime.fromisoformat(data['start_date'])
            end_date = datetime.fromisoformat(data['end_date'])

            # 查询温度场数据
            fields = TemperatureField.objects.filter(
                timestamp__gte=start_date,
                timestamp__lte=end_date
            ).order_by('timestamp')

            # 格式化数据
            result = []
            for field in fields:
                result.append({
                    'timestamp': field.timestamp.isoformat(),
                    'wind_speed': field.wind_speed,
                    'field_data_summary': {
                        'min': min(field.field_data),
                        'max': max(field.field_data),
                        'avg': sum(field.field_data) / len(field.field_data)
                    }
                })

            return JsonResponse({
                'success': True,
                'data': result
            })
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e)
            }, status=400)

    return JsonResponse({'success': False, 'error': 'Only POST method is allowed'}, status=405)


@login_required
@csrf_exempt
def export_temperature_data(request):
    """导出特定时间段的温度数据为CSV"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            start_date = datetime.fromisoformat(data['start_date'])
            end_date = datetime.fromisoformat(data['end_date'])

            # 查询传感器温度数据
            readings = TemperatureReading.objects.filter(
                timestamp__gte=start_date,
                timestamp__lte=end_date
            ).select_related('sensor_point').order_by('timestamp')

            # 转换为DataFrame
            data_dict = {
                'timestamp': [],
                'sensor_id': [],
                'temperature': [],
                'x_coord': [],
                'y_coord': [],
                'z_coord': []
            }

            for reading in readings:
                data_dict['timestamp'].append(reading.timestamp)
                data_dict['sensor_id'].append(reading.sensor_point.sensor_id)
                data_dict['temperature'].append(reading.temperature)
                data_dict['x_coord'].append(reading.sensor_point.x_coord)
                data_dict['y_coord'].append(reading.sensor_point.y_coord)
                data_dict['z_coord'].append(reading.sensor_point.z_coord)

            df = pd.DataFrame(data_dict)
            csv_data = df.to_csv(index=False)

            response = HttpResponse(csv_data, content_type='text/csv')
            response['Content-Disposition'] = f'attachment; filename="temperature_data_{start_date.date()}_to_{end_date.date()}.csv"'
            return response
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e)
            }, status=400)

    return JsonResponse({'success': False, 'error': 'Only POST method is allowed'}, status=405)
