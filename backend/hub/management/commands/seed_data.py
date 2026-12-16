from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from hub.models import Organisation, ProcessedSignal, RawSignal, SignalNote, Team

User = get_user_model()


class Command(BaseCommand):
    help = "Seed initial organisation, teams, users (Admin/Manager/Member), and sample signals"

    def handle(self, *args, **options):
        org, _ = Organisation.objects.get_or_create(
            name="Apex Global Supply",
            defaults={"default_currency": "USD"},
        )

        emea_team, _ = Team.objects.get_or_create(
            organisation=org,
            name="EMEA Freight & FX",
            defaults={
                "region_name": "Rotterdam Port",
                "latitude": Decimal("51.9244"),
                "longitude": Decimal("4.4777"),
                "target_currency": "EUR",
            },
        )

        apac_team, _ = Team.objects.get_or_create(
            organisation=org,
            name="APAC Sourcing",
            defaults={
                "region_name": "Singapore Hub",
                "latitude": Decimal("1.3521"),
                "longitude": Decimal("103.8198"),
                "target_currency": "SGD",
            },
        )

        users_spec = [
            ("admin_ops", "ADMIN", emea_team, True),
            ("manager_emea", "MANAGER", emea_team, False),
            ("member_emea", "MEMBER", emea_team, False),
            ("manager_apac", "MANAGER", apac_team, False),
            ("member_apac", "MEMBER", apac_team, False),
        ]

        created_users = {}
        for username, role, team, is_staff in users_spec:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "email": f"{username}@apexsupply.example.com",
                    "organisation": org,
                    "team": team,
                    "role": role,
                    "is_staff": is_staff,
                    "is_superuser": is_staff,
                },
            )
            if created:
                user.set_password("SupplyHub!2026")
                user.save()
            created_users[username] = user

        raw_seed, _ = RawSignal.objects.get_or_create(
            source_name=RawSignal.Source.NEWS,
            external_key="seed-port-advisory-001",
            defaults={
                "payload": {
                    "title": "Rotterdam Terminal Maintenance Window",
                    "summary": "Scheduled crane maintenance may add 12-18 hours to berth turnaround.",
                    "severity": "MEDIUM",
                },
                "is_processed": True,
            },
        )

        signal, _ = ProcessedSignal.objects.get_or_create(
            organisation=org,
            team=emea_team,
            raw_signal=raw_seed,
            title="Rotterdam Terminal Maintenance Window",
            defaults={
                "assigned_to": created_users["member_emea"],
                "source_name": RawSignal.Source.NEWS,
                "summary": "Scheduled crane maintenance may add 12-18 hours to berth turnaround.",
                "metric_value": Decimal("15.0000"),
                "risk_level": ProcessedSignal.RiskLevel.MEDIUM,
            },
        )

        SignalNote.objects.get_or_create(
            signal=signal,
            author=created_users["manager_emea"],
            body="Monitor container dwell times and alert procurement if delays exceed 24h.",
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded org '{org.name}', {Team.objects.count()} teams, and {User.objects.count()} users."
            )
        )