from django.core.management.base import BaseCommand
import numpy as np
from temperature_field.models import SensorPoint, WindSensor


class Command(BaseCommand):
    help = '初始化传感器数据'

    def handle(self, *args, **kwargs):
        self.stdout.write('开始初始化传感器数据...')

        # 清除现有数据
        SensorPoint.objects.all().delete()
        WindSensor.objects.all().delete()

        # 创建150个传感器点位
        # 这里只是示例，你需要根据实际情况设置坐标
        for i in range(150):
            x = np.random.uniform(-10, 10)
            y = np.random.uniform(-10, 10)
            z = np.random.uniform(0, 50)

            SensorPoint.objects.create(
                sensor_id=f'TEMP_{i + 1:03d}',
                x_coord=x,
                y_coord=y,
                z_coord=z,
                description=f'温度传感器 #{i + 1}'
            )

        self.stdout.write(self.style.SUCCESS('成功创建150个温度传感器点位'))

        # 创建风速传感器
        WindSensor.objects.create(
            sensor_id='WIND_001',
            description='主风速传感器'
        )

        self.stdout.write(self.style.SUCCESS('成功创建风速传感器'))
        self.stdout.write(self.style.SUCCESS('传感器数据初始化完成'))