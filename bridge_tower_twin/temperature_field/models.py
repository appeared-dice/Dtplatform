from django.db import models


class SensorPoint(models.Model):
    sensor_id = models.CharField(max_length=50, unique=True)
    x_coord = models.FloatField()
    y_coord = models.FloatField()
    z_coord = models.FloatField()
    description = models.CharField(max_length=200, blank=True)

    def __str__(self):
        return self.sensor_id


class WindSensor(models.Model):
    sensor_id = models.CharField(max_length=50, unique=True)
    description = models.CharField(max_length=200, blank=True)

    def __str__(self):
        return self.sensor_id


class TemperatureReading(models.Model):
    sensor_point = models.ForeignKey(SensorPoint, on_delete=models.CASCADE)
    timestamp = models.DateTimeField(auto_now_add=True)
    temperature = models.FloatField()

    class Meta:
        indexes = [
            models.Index(fields=['timestamp']),
            models.Index(fields=['sensor_point']),
        ]


class WindReading(models.Model):
    wind_sensor = models.ForeignKey(WindSensor, on_delete=models.CASCADE)
    timestamp = models.DateTimeField(auto_now_add=True)
    wind_speed = models.FloatField()

    class Meta:
        indexes = [
            models.Index(fields=['timestamp']),
        ]


class TemperatureField(models.Model):
    timestamp = models.DateTimeField(auto_now_add=True)
    field_data = models.JSONField()  # 存储13626个点的温度数据
    wind_speed = models.FloatField()

    class Meta:
        indexes = [
            models.Index(fields=['timestamp']),
        ]
