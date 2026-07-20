"""Hook into Alliance Auth — Sovereignty Structures Timer."""

from django.utils.translation import gettext_lazy as _

from allianceauth import hooks
from allianceauth.services.hooks import MenuItemHook, UrlHook

from sovtimer import urls


class SovTimerMenuItem(MenuItemHook):
    """Menu-item in de sidebar (alleen voor wie basic_access heeft)."""

    def __init__(self):
        MenuItemHook.__init__(
            self,
            _("Sovereignty Timers"),
            "fas fa-hourglass-half fa-fw",
            "sovtimer:index",
            navactive=["sovtimer:"],
        )

    def render(self, request):
        if request.user.has_perm("sovtimer.basic_access"):
            return MenuItemHook.render(self, request)
        return ""


@hooks.register("menu_item_hook")
def register_menu():
    return SovTimerMenuItem()


@hooks.register("url_hook")
def register_urls():
    return UrlHook(urls, "sovtimer", r"^sovereignty-timer/")
