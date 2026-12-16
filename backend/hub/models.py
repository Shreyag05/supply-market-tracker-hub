from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models


class Organisation(models.Model):
    name = models.CharField(max_length=120, unique=True)
    default_currency = models.CharField(max_length=3, default="USD")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Team(models.Model):
    organisation = models.ForeignKey(
        Organisation, on_delete=models.CASCADE, related_name="teams"
    )
    name = models.CharField(max_length=120)
    region_name = models.CharField(max_length=120)
    latitude = models.DecimalField(max_digits=7, decimal_places=4)
    longitude = models.DecimalField(max_digits=7, decimal_places=4)
    target_currency = models.CharField(max_length=3, default="EUR")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("organisation", "name")

    def __str__(self):
        return f"{self.organisation.name} - {self.name}"


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Admin"
        MANAGER = "MANAGER", "Manager"
        MEMBER = "MEMBER", "Member"

    organisation = models.ForeignKey(
        Organisation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="users",
    )
    team = models.ForeignKey(
        Team,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="members",
    )
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.MEMBER)

    def __str__(self):
        return f"{self.username} ({self.role})"


class RawSignal(models.Model):
    class Source(models.TextChoices):
        FRANKFURTER = "frankfurter", "Frankfurter FX"
        OPEN_METEO = "open_meteo", "Open-Meteo Weather"
        NEWS = "news", "Supply News Feed"

    source_name = models.CharField(max_length=20, choices=Source.choices)
    external_key = models.CharField(max_length=200)
    payload = models.JSONField()
    fetched_at = models.DateTimeField(auto_now_add=True)
    is_processed = models.BooleanField(default=False)

    class Meta:
        unique_together = ("source_name", "external_key")

    def __str__(self):
        return f"{self.source_name}:{self.external_key}"


class ProcessedSignal(models.Model):
    class RiskLevel(models.TextChoices):
        LOW = "LOW", "Low"
        MEDIUM = "MEDIUM", "Medium"
        HIGH = "HIGH", "High"

    organisation = models.ForeignKey(
        Organisation, on_delete=models.CASCADE, related_name="signals"
    )
    team = models.ForeignKey(
        Team,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="signals",
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_signals",
    )
    raw_signal = models.ForeignKey(
        RawSignal, on_delete=models.CASCADE, related_name="processed_signals"
    )
    source_name = models.CharField(max_length=20)
    title = models.CharField(max_length=200)
    summary = models.TextField()
    metric_value = models.DecimalField(
        max_digits=12, decimal_places=4, null=True, blank=True
    )
    risk_level = models.CharField(
        max_length=10, choices=RiskLevel.choices, default=RiskLevel.LOW
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"[{self.risk_level}] {self.title}"


class SignalNote(models.Model):
    signal = models.ForeignKey(
        ProcessedSignal, on_delete=models.CASCADE, related_name="notes"
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notes"
    )
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Note by {self.author.username} on {self.signal_id}"