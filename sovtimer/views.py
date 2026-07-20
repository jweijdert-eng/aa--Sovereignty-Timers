"""Views — Sovereignty Structures Timer."""

from django.contrib.auth.decorators import login_required, permission_required
from django.core.handlers.wsgi import WSGIRequest
from django.http import HttpResponse
from django.shortcuts import render

from .models import Config
from .sov import timers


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
