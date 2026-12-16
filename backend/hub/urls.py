from django.urls import include, path
from rest_framework.routers import DefaultRouter
from hub.views import CurrentUserView, ProcessedSignalViewSet, TeamViewSet

router = DefaultRouter()
router.register(r"teams", TeamViewSet, basename="team")
router.register(r"signals", ProcessedSignalViewSet, basename="signal")

urlpatterns = [
    path("me/", CurrentUserView.as_view(), name="current-user"),
    path("", include(router.urls)),
]