"""Admin — Sovereignty Timer instellingen (singleton)."""

from django.contrib import admin
from django.core.cache import cache
from django.utils.translation import gettext_lazy as _

from .models import Config


@admin.register(Config)
class ConfigAdmin(admin.ModelAdmin):
    list_display = ("label", "region_id")
    fields = ("region_id", "region_name")

    @admin.display(description=_("Instellingen"))
    def label(self, obj):
        return obj.region_name or "⚙ Sovereignty Timer — klik om in te stellen"

    def save_model(self, request, obj, form, change):
        # Regio-naam automatisch opzoeken als een id is gezet maar geen naam.
        if obj.region_id and not obj.region_name:
            try:
                from .sov import _get, ESI
                d = _get(f"{ESI}/universe/regions/{obj.region_id}/?datasource=tranquility")
                if isinstance(d, dict) and d.get("name"):
                    obj.region_name = d["name"]
            except Exception:  # noqa: BLE001
                pass
        super().save_model(request, obj, form, change)
        # Caches legen zodat de nieuwe regio meteen laadt.
        cache.delete(f"sov_timers_{obj.region_id}")
        cache.delete(f"sov_regionmap_{obj.region_id}")

    def _can(self, request):
        return request.user.is_superuser or request.user.has_perm("sovtimer.manage_settings")

    def has_view_permission(self, request, obj=None):
        return self._can(request)

    def has_add_permission(self, request):
        return self._can(request) and not Config.objects.exists()

    def has_change_permission(self, request, obj=None):
        return self._can(request)

    def has_delete_permission(self, request, obj=None):
        return self._can(request)
