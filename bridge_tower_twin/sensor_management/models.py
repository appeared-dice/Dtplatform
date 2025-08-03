from django.db import models


class SensorStatus(models.Model):
    STATUS_CHOICES = (
        ('online', '在线'),
        ('offline', '离线'),
        ('error', '错误'),
        ('maintenance', '维护中'),
    )

    sensor_id = models.CharField(max_length=50, unique=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='offline')
    last_update = models.DateTimeField(auto_now=True)
    notes = models.TextField(blank=True)

    def __str__(self):
        return f"{self.sensor_id} - {self.status}"