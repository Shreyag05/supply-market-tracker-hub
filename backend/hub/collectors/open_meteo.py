from decimal import Decimal
import requests
from hub.models import ProcessedSignal, RawSignal, Team

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"


def _classify_wind_risk(wind_kmh: Decimal) -> str:
    if wind_kmh >= Decimal("45"):
        return ProcessedSignal.RiskLevel.HIGH
    if wind_kmh >= Decimal("25"):
        return ProcessedSignal.RiskLevel.MEDIUM
    return ProcessedSignal.RiskLevel.LOW


def collect_open_meteo_signals() -> int:
    teams = list(Team.objects.select_related("organisation").all())
    created_count = 0

    for team in teams:
        params = {
            "latitude": float(team.latitude),
            "longitude": float(team.longitude),
            "current": "temperature_2m,wind_speed_10m",
        }
        response = requests.get(OPEN_METEO_URL, params=params, timeout=15)
        response.raise_for_status()
        data = response.json()

        current = data.get("current", {})
        obs_time = current.get("time", "current")
        wind_val = Decimal(str(current.get("wind_speed_10m", 0)))
        temp_val = Decimal(str(current.get("temperature_2m", 0)))
        external_key = f"team-{team.id}-{obs_time}"

        raw_signal, _ = RawSignal.objects.get_or_create(
            source_name=RawSignal.Source.OPEN_METEO,
            external_key=external_key,
            defaults={"payload": data, "is_processed": False},
        )

        risk = _classify_wind_risk(wind_val)
        title = f"Weather Alert ({team.region_name}): Wind {wind_val} km/h"

        _, created = ProcessedSignal.objects.get_or_create(
            organisation=team.organisation,
            team=team,
            raw_signal=raw_signal,
            source_name=RawSignal.Source.OPEN_METEO,
            title=title,
            defaults={
                "summary": (
                    f"Observed at {obs_time} near {team.region_name}: "
                    f"wind {wind_val} km/h, temp {temp_val}°C."
                ),
                "metric_value": wind_val,
                "risk_level": risk,
            },
        )
        if created:
            created_count += 1

        if not raw_signal.is_processed:
            raw_signal.is_processed = True
            raw_signal.save(update_fields=["is_processed"])

    return created_count