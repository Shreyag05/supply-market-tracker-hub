from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from hub.collectors.frankfurter import collect_frankfurter_signals
from hub.collectors.news import collect_news_signals
from hub.collectors.open_meteo import collect_open_meteo_signals
from hub.models import ProcessedSignal, SignalNote, Team
from hub.permissions import IsAdminRole, SignalRolePermission
from hub.serializers import (
    ProcessedSignalSerializer,
    SignalNoteSerializer,
    TeamSerializer,
    UserProfileSerializer,
)


class CurrentUserView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        serializer = UserProfileSerializer(request.user)
        return Response(serializer.data)


class TeamViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = TeamSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Team.objects.filter(organisation=self.request.user.organisation)


class ProcessedSignalViewSet(viewsets.ModelViewSet):
    serializer_class = ProcessedSignalSerializer
    permission_classes = [SignalRolePermission]

    def get_queryset(self):
        user = self.request.user
        qs = ProcessedSignal.objects.select_related(
            "team", "assigned_to", "organisation"
        ).filter(organisation=user.organisation)

        if user.role == "MEMBER":
            qs = qs.filter(team=user.team)

        source = self.request.query_params.get("source")
        risk = self.request.query_params.get("risk_level")
        team_id = self.request.query_params.get("team")

        if source:
            qs = qs.filter(source_name=source)
        if risk:
            qs = qs.filter(risk_level=risk)
        if team_id:
            qs = qs.filter(team_id=team_id)

        return qs.order_by("-created_at")

    @action(detail=True, methods=["post"], url_path="notes")
    def add_note(self, request, pk=None):
        signal = self.get_object()
        serializer = SignalNoteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(signal=signal, author=request.user)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(
        detail=False,
        methods=["post"],
        url_path="collect",
        permission_classes=[IsAdminRole],
    )
    def trigger_collect(self, request):
        results = {
            "frankfurter": collect_frankfurter_signals(),
            "open_meteo": collect_open_meteo_signals(),
            "news": collect_news_signals(),
        }
        return Response({"collected": results}, status=status.HTTP_200_OK)