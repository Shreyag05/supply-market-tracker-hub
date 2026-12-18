from decimal import Decimal
from email.utils import parsedate_to_datetime
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from django.utils import timezone
from hub.models import Organisation, ProcessedSignal, RawSignal, Team
import hashlib

GOOGLE_NEWS_RSS_FEEDS = [
    ("EMEA Freight & FX", "Rotterdam port OR Europe freight OR Suez shipping when:7d"),
    ("APAC Sourcing", "Singapore port OR APAC supply chain OR Malacca shipping when:7d"),
]


def _pick_risk(title: str) -> str:
    lower = title.lower()
    if any(word in lower for word in ("strike", "closure", "halt", "crisis", "blockade", "surge")):
        return ProcessedSignal.RiskLevel.HIGH
    if any(word in lower for word in ("delay", "congestion", "tariff", "maintenance", "warning")):
        return ProcessedSignal.RiskLevel.MEDIUM
    return ProcessedSignal.RiskLevel.LOW


def collect_news_signals(max_per_team: int = 3) -> int:
    org = Organisation.objects.first()
    if not org:
        return 0

    teams_by_name = {
        team.name: team for team in Team.objects.filter(organisation=org)
    }
    fallback_team = Team.objects.filter(organisation=org).first()

    created_count = 0
    for team_name, query in GOOGLE_NEWS_RSS_FEEDS:
        team = teams_by_name.get(team_name, fallback_team)
        if not team:
            continue

        encoded_q = urllib.parse.quote_plus(query)
        url = f"https://news.google.com/rss/search?q={encoded_q}&hl=en-US&gl=US&ceid=US:en"

        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            xml_bytes = resp.read()

        root = ET.fromstring(xml_bytes)
        for item in root.findall("./channel/item")[:max_per_team]:
            title = (item.findtext("title") or "").strip()
            if not title:
                continue

            link = (item.findtext("link") or "").strip()
            pub_raw = (item.findtext("pubDate") or "").strip()
            source_label = (item.findtext("source") or "Google News RSS").strip()

            try:
                published_at = parsedate_to_datetime(pub_raw)
            except Exception:
                published_at = timezone.now()

            digest = hashlib.sha256(f"{team.name}|{title}|{link}".encode("utf-8")).hexdigest()
            external_key = f"rss-{digest[:40]}"
            payload = {
                "title": title,
                "link": link,
                "pubDate": pub_raw,
                "source": source_label,
                "team": team.name,
            }

            raw_signal, _ = RawSignal.objects.get_or_create(
                source_name=RawSignal.Source.NEWS,
                external_key=external_key,
                defaults={"payload": payload, "is_processed": False},
            )

            _, created = ProcessedSignal.objects.get_or_create(
                organisation=org,
                team=team,
                raw_signal=raw_signal,
                source_name=RawSignal.Source.NEWS,
                title=title[:200],
                defaults={
                    "summary": (
                        f"{source_label} ({published_at.strftime('%Y-%m-%d %H:%M UTC')}): "
                        f"{link or title}"
                    ),
                    "metric_value": Decimal("1.0000"),
                    "risk_level": _pick_risk(title),
                },
            )
            if created:
                created_count += 1

            if not raw_signal.is_processed:
                raw_signal.is_processed = True
                raw_signal.save(update_fields=["is_processed"])

    return created_count