from django.urls import include, path, register_converter

from core import views
from core.paths import Segment
from progression.views import Avatars, EquipAvatar, Leaderboard, Profile
from races.views import History, MatchDetail

register_converter(Segment, "segment")

# The parameter names are part of the Prometheus route labels (/api/users/:username).
urlpatterns = [
    # For Prometheus only: nginx forwards /api/* and nothing else to this service.
    path("metrics", views.metrics),
    path("api/health", views.Health.as_view()),
    path("api/auth/", include("accounts.urls")),
    path("api/me/avatars", Avatars.as_view()),
    path("api/me/avatar", EquipAvatar.as_view()),
    path("api/users/<segment:username>", Profile.as_view()),
    path("api/users/<segment:username>/matches", History.as_view()),
    path("api/matches/<segment:id>", MatchDetail.as_view()),
    path("api/leaderboard", Leaderboard.as_view()),
]

handler404 = "core.errors.not_found"
handler500 = "core.errors.server_error"
