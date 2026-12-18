from django.conf import settings
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.views.decorators.csrf import ensure_csrf_cookie
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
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

User = get_user_model()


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

    def perform_create(self, serializer):
        serializer.save(organisation=self.request.user.organisation)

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

    @action(
        detail=True,
        methods=["post"],
        url_path="notes",
        permission_classes=[IsAuthenticated, SignalRolePermission],
    )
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


@api_view(["GET"])
@permission_classes([AllowAny])
@ensure_csrf_cookie
def csrf_token_view(request):
    return Response({"detail": "CSRF cookie set"})


@api_view(["POST"])
@permission_classes([AllowAny])
def login_view(request):
    username = request.data.get("username", "").strip()
    password = request.data.get("password", "")
    user = authenticate(request, username=username, password=password)
    if user is None:
        return Response(
            {"detail": "Invalid username or password."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    login(request, user)
    return Response({"detail": "Logged in successfully."})


@api_view(["POST"])
@permission_classes([AllowAny])
def google_login_view(request):
    credential = request.data.get("credential", "")
    if not credential:
        return Response(
            {"detail": "Missing Google credential."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if not getattr(settings, "GOOGLE_CLIENT_ID", ""):
        return Response(
            {"detail": "Google Sign-In is not configured on the server."},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    try:
        id_info = id_token.verify_oauth2_token(
            credential,
            google_requests.Request(),
            settings.GOOGLE_CLIENT_ID,
        )
    except ValueError:
        return Response(
            {"detail": "Invalid or expired Google token."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if not id_info.get("email_verified"):
        return Response(
            {"detail": "Google email address is not verified."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    email = (id_info.get("email") or "").strip().lower()
    user = User.objects.filter(email__iexact=email, is_active=True).first()

    if user is None:
        return Response(
            {
                "detail": "No provisioned account matches this Google email. Ask your admin to create your account."
            },
            status=status.HTTP_403_FORBIDDEN,
        )

    login(request, user)
    return Response({"detail": "Logged in with Google successfully."})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def logout_view(request):
    logout(request)
    return Response({"detail": "Logged out successfully."})