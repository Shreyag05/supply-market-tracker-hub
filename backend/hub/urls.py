from django.urls import include, path
from rest_framework.routers import DefaultRouter
from hub.views import CurrentUserView, ProcessedSignalViewSet, TeamViewSet
from hub.views import csrf_token_view, login_view, logout_view, google_login_view

router = DefaultRouter()
router.register(r"teams", TeamViewSet, basename="team")
router.register(r"signals", ProcessedSignalViewSet, basename="signal")

urlpatterns = [
    path("me/", CurrentUserView.as_view(), name="current-user"),
    path("", include(router.urls)),
    path("auth/csrf/", csrf_token_view, name="auth-csrf"),
    path("auth/login/", login_view, name="auth-login"),
    path("auth/logout/", logout_view, name="auth-logout"),
    path("auth/google/", google_login_view, name="google-login"),
]