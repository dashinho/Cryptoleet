"""The game service's HTTP routes, for Docker's health check and Prometheus. nginx forwards only
/ws to this service, so nobody outside the Docker network can reach them."""
from django.http import HttpResponse, JsonResponse
from django.urls import path
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from races import metrics


async def health(request):
    return JsonResponse({"ok": True, "rooms": len(request.scope["manager"].rooms)})


async def show_metrics(request):
    # Read at the moment Prometheus asks, so the two gauges are always exact.
    manager = request.scope["manager"]
    metrics.ws_connections.set(len(manager.sockets))
    metrics.rooms.clear()
    for state, count in manager.room_states().items():
        metrics.rooms.labels(state).set(count)
    return HttpResponse(generate_latest(), content_type=CONTENT_TYPE_LATEST)


urlpatterns = [path("health", health), path("metrics", show_metrics)]

handler404 = "core.errors.not_found"
handler500 = "core.errors.server_error"
