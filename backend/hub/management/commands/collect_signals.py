from django.core.management.base import BaseCommand
from hub.collectors.frankfurter import collect_frankfurter_signals
from hub.collectors.news import collect_news_signals
from hub.collectors.open_meteo import collect_open_meteo_signals


class Command(BaseCommand):
    help = "Run Frankfurter, Open-Meteo, and News collectors to populate signals"

    def add_arguments(self, parser):
        parser.add_argument(
            "--source",
            choices=["all", "frankfurter", "open_meteo", "news"],
            default="all",
        )

    def handle(self, *args, **options):
        source = options["source"]
        results = {}

        if source in ("all", "frankfurter"):
            results["frankfurter"] = collect_frankfurter_signals()
        if source in ("all", "open_meteo"):
            results["open_meteo"] = collect_open_meteo_signals()
        if source in ("all", "news"):
            results["news"] = collect_news_signals()

        self.stdout.write(self.style.SUCCESS(f"Collected new processed signals: {results}"))