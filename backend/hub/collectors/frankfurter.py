from decimal import Decimal
import requests
from hub.models import ProcessedSignal, RawSignal, Team

FRANKFURTER_LATEST_URL = "https://api.frankfurter.dev/v1/latest"


def collect_frankfurter_signals(base_currency: str = "USD") -> int:
    teams = list(Team.objects.select_related("organisation").all())
    if not teams:
        return 0

    symbols = sorted(
        {t.target_currency.upper() for t in teams if t.target_currency.upper() != base_currency}
    )
    params = {"base": base_currency}
    if symbols:
        params["symbols"] = ",".join(symbols)

    response = requests.get(FRANKFURTER_LATEST_URL, params=params, timeout=15)
    response.raise_for_status()
    data = response.json()

    rate_date = data.get("date", "latest")
    rates = data.get("rates", {})
    external_key = f"{base_currency}-{rate_date}"

    raw_signal, _ = RawSignal.objects.get_or_create(
        source_name=RawSignal.Source.FRANKFURTER,
        external_key=external_key,
        defaults={"payload": data, "is_processed": False},
    )

    created_count = 0
    for team in teams:
        target = team.target_currency.upper()
        if target == base_currency:
            rate_val = Decimal("1.0000")
        elif target in rates:
            rate_val = Decimal(str(rates[target]))
        else:
            continue

        title = f"FX Rate: {base_currency}/{target} ({rate_date})"
        _, created = ProcessedSignal.objects.get_or_create(
            organisation=team.organisation,
            team=team,
            raw_signal=raw_signal,
            source_name=RawSignal.Source.FRANKFURTER,
            title=title,
            defaults={
                "summary": f"Latest reference rate for {base_currency} to {target} on {rate_date}: {rate_val}.",
                "metric_value": rate_val,
                "risk_level": ProcessedSignal.RiskLevel.LOW,
            },
        )
        if created:
            created_count += 1

    if created_count > 0 or not raw_signal.is_processed:
        raw_signal.is_processed = True
        raw_signal.save(update_fields=["is_processed"])

    return created_count