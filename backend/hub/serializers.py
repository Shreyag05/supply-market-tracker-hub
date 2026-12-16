from django.contrib.auth import get_user_model
from rest_framework import serializers
from hub.models import ProcessedSignal, SignalNote, Team

User = get_user_model()


class TeamSerializer(serializers.ModelSerializer):
    class Meta:
        model = Team
        fields = [
            "id",
            "name",
            "region_name",
            "latitude",
            "longitude",
            "target_currency",
        ]


class UserProfileSerializer(serializers.ModelSerializer):
    team = TeamSerializer(read_only=True)
    organisation_name = serializers.CharField(
        source="organisation.name", read_only=True
    )

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "role",
            "organisation",
            "organisation_name",
            "team",
        ]


class SignalNoteSerializer(serializers.ModelSerializer):
    author_username = serializers.CharField(
        source="author.username", read_only=True
    )

    class Meta:
        model = SignalNote
        fields = [
            "id",
            "signal",
            "author",
            "author_username",
            "body",
            "created_at",
        ]
        read_only_fields = ["id", "signal", "author", "author_username", "created_at"]


class ProcessedSignalSerializer(serializers.ModelSerializer):
    team_name = serializers.CharField(source="team.name", read_only=True)
    assigned_to_username = serializers.CharField(
        source="assigned_to.username", read_only=True, default=None
    )
    notes = SignalNoteSerializer(many=True, read_only=True)

    class Meta:
        model = ProcessedSignal
        fields = [
            "id",
            "organisation",
            "team",
            "team_name",
            "assigned_to",
            "assigned_to_username",
            "source_name",
            "title",
            "summary",
            "metric_value",
            "risk_level",
            "created_at",
            "notes",
        ]
        read_only_fields = [
            "id",
            "organisation",
            "source_name",
            "title",
            "summary",
            "metric_value",
            "created_at",
            "notes",
        ]