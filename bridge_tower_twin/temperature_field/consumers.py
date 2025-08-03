import json
from channels.generic.websocket import AsyncWebsocketConsumer
import numpy as np
from asgiref.sync import sync_to_async
from .ml_model import predictor
from .models import SensorPoint, WindSensor, TemperatureField


class TemperatureFieldConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        await self.accept()

    async def disconnect(self, close_code):
        pass

    async def receive(self, text_data):
        """接收传感器数据并发送预测的温度场"""
        data = json.loads(text_data)

        if data['type'] == 'sensor_update':
            # 获取传感器数据
            sensor_data = np.array(data['sensor_data'])
            coordinates = np.array(data['coordinates'])
            wind_speed = float(data['wind_speed'])

            # 预测温度场
            try:
                temperature_field = await self.predict_field(sensor_data, coordinates, wind_speed)

                # 发送更新后的温度场数据
                await self.send(text_data=json.dumps({
                    'type': 'temperature_field_update',
                    'temperature_field': temperature_field.tolist(),
                    'timestamp': data['timestamp']
                }))
            except Exception as e:
                await self.send(text_data=json.dumps({
                    'type': 'error',
                    'message': str(e)
                }))

    @sync_to_async
    def predict_field(self, sensor_data, coordinates, wind_speed):
        """使用同步函数预测温度场"""
        # 确保模型已加载
        if predictor.model is None:
            predictor.load_model()

        temperature_field = predictor.predict(sensor_data, coordinates, wind_speed)

        # 保存温度场数据到数据库
        TemperatureField.objects.create(
            field_data=temperature_field.tolist(),
            wind_speed=wind_speed
        )

        return temperature_field
