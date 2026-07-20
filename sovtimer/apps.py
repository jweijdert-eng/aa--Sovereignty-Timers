"""App Configuration"""

from django.apps import AppConfig

from sovtimer import __version__


class SovTimerConfig(AppConfig):
    name = "sovtimer"
    label = "sovtimer"
    verbose_name = f"Sovereignty Structures Timer v{__version__}"
