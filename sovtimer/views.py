"""Views — Sovereignty Structures Timer."""

import logging

import requests

from django.contrib.auth.decorators import login_required, permission_required
from django.core.handlers.wsgi import WSGIRequest
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from esi.decorators import token_required
from esi.models import Token

from .models import Config
from .sov import timers

logger = logging.getLogger(__name__)

WAYPOINT_SCOPE = "esi-ui.write_waypoint.v1"


def _waypoint_token(user):
    """Een geldig token met de waypoint-scope voor deze gebruiker (main eerst)."""
    qs = Token.objects.filter(user=user, scopes__name=WAYPOINT_SCOPE)
    main = getattr(getattr(user, "profile", None), "main_character", None)
    if main:
        t = qs.filter(character_id=main.character_id).first()
        if t:
            return t
    return qs.first()


@login_required
@permission_required("sovtimer.basic_access")
def index(request: WSGIRequest) -> HttpResponse:
    """Sov-structuren + kwetsbaarheidstimers van de ingestelde regio."""
    cfg = Config.load()
    data = timers(cfg.region_id, force=request.GET.get("refresh") == "1")

    filt = request.GET.get("filter", "all")
    rows = data["rows"]
    if filt == "vulnerable":
        rows = [r for r in rows if r["status"] in ("vulnerable", "campaign")]
    elif filt == "campaign":
        rows = [r for r in rows if r["status"] == "campaign"]

    return render(request, "sovtimer/sovtimer.html", {
        **data,
        "rows": rows,
        "filter": filt,
    })


@login_required
@permission_required("sovtimer.basic_access")
@require_POST
def set_waypoint(request: WSGIRequest) -> JsonResponse:
    """Zet een systeem als in-game destination (autopilot) op het character van
    de gebruiker dat de waypoint-scope heeft."""
    try:
        system_id = int(request.POST.get("system_id") or 0)
    except (TypeError, ValueError):
        system_id = 0
    if not system_id:
        return JsonResponse({"ok": False, "error": "geen systeem"}, status=400)

    token = _waypoint_token(request.user)
    if not token:
        return JsonResponse({"ok": False, "need_token": True}, status=403)
    try:
        access = token.valid_access_token()
    except Exception:  # noqa: BLE001
        return JsonResponse({"ok": False, "need_token": True}, status=403)

    try:
        r = requests.post(
            "https://esi.evetech.net/latest/ui/autopilot/waypoint/",
            params={"add_to_beginning": "false", "clear_other_waypoints": "true",
                    "destination_id": system_id, "datasource": "tranquility"},
            headers={"Authorization": f"Bearer {access}"}, timeout=10,
        )
    except Exception as e:  # noqa: BLE001
        logger.warning("SovTimer waypoint faalde: %s", e)
        return JsonResponse({"ok": False, "status": 0}, status=502)

    ok = r.status_code in (200, 204)
    return JsonResponse({"ok": ok, "status": r.status_code, "character": token.character_name})


@login_required
@permission_required("sovtimer.basic_access")
@token_required(scopes=[WAYPOINT_SCOPE])
def grant_waypoint(request: WSGIRequest, token) -> HttpResponse:
    """Eenmalig de waypoint-scope koppelen; daarna terug naar de tabel."""
    return redirect("sovtimer:index")
