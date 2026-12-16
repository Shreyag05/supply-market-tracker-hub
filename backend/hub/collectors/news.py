from decimal import Decimal
import requests
from hub.models import Organisation, ProcessedSignal, RawSignal, Team

HN_TOP_STORIES_URL = "https://hacker-news.firebaseio.com/v0/topstories.json"
HN_NEW_STORIES_URL = "https://hacker-news.firebaseio.com/v0/newstories.json"
HN_ITEM_URL = "https://hacker-news.firebaseio.com/v0/item/{item_id}.json"

SUPPLY_KEYWORDS = (
    "supply",
    "port",
    "shipping",
    "freight",
    "logistics",
    "tariff",
    "trade",
    "semiconductor",
    "chip",
    "energy",
    "market",
    "manufacturing",
)


def collect_news_signals(limit: int = 60) -> int:
    org = Organisation.objects.first()
    if not org:
        return 0
    default_team = Team.objects.filter(organisation=org).first()

    resp = requests.get(HN_TOP_STORIES_URL, timeout=15)
    resp.raise_for_status()
    story_ids = resp.json()[:limit]

    created_count = 0
    for story_id in story_ids:
        item_resp = requests.get(HN_ITEM_URL.format(item_id=story_id), timeout=10)
        if not item_resp.ok:
            continue
        item = item_resp.json() or {}
        title = (item.get("title") or "").strip()
        if not title:
            continue

        lower_title = title.lower()
        if not any(kw in lower_title for kw in SUPPLY_KEYWORDS):
            continue

        external_key = f"hn-{story_id}"
        raw_signal, _ = RawSignal.objects.get_or_create(
            source_name=RawSignal.Source.NEWS,
            external_key=external_key,
            defaults={"payload": item, "is_processed": False},
        )

        score = Decimal(str(item.get("score", 0)))
        risk = (
            ProcessedSignal.RiskLevel.MEDIUM
            if score >= Decimal("50")
            else ProcessedSignal.RiskLevel.LOW
        )

        _, created = ProcessedSignal.objects.get_or_create(
            organisation=org,
            team=default_team,
            raw_signal=raw_signal,
            source_name=RawSignal.Source.NEWS,
            title=title[:200],
            defaults={
                "summary": item.get("url") or f"Market/supply feed item #{story_id} (score: {score}).",
                "metric_value": score,
                "risk_level": risk,
            },
        )
        if created:
            created_count += 1

        if not raw_signal.is_processed:
            raw_signal.is_processed = True
            raw_signal.save(update_fields=["is_processed"])

    return created_count