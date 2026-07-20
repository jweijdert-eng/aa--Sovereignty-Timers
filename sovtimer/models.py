"""Models — Sovereignty Structures Timer."""

from django.db import models
from django.utils.translation import gettext_lazy as _


class General(models.Model):
    """Meta-model voor permissies."""

    class Meta:
        managed = False
        default_permissions = ()
        permissions = (
            ("basic_access", _("Kan de Sovereignty Timers bekijken")),
            ("manage_settings", _("Kan de Sovereignty Timer-instellingen beheren")),
        )


class Config(models.Model):
    """Eén rij met instellingen (singleton), bewerkbaar via het admin-paneel."""

    region_id = models.BigIntegerField(
        default=10000053, verbose_name=_("Regio-id"),
        help_text=_("De EVE regio waarvan de sov-structuren getoond worden. "
                    "Default 10000053 = Cobalt Edge."),
    )
    region_name = models.CharField(
        max_length=100, blank=True, default="Cobalt Edge", verbose_name=_("Regio-naam"),
        help_text=_("Wordt automatisch opgezocht bij opslaan; anders zelf invullen."),
    )

    class Meta:
        default_permissions = ()
        verbose_name = _("instellingen")
        verbose_name_plural = _("instellingen")

    def __str__(self) -> str:
        return "Sovereignty Timer instellingen"

    def save(self, *args, **kwargs):
        self.pk = 1  # singleton
        super().save(*args, **kwargs)

    @classmethod
    def load(cls) -> "Config":
        obj, _created = cls.objects.get_or_create(pk=1)
        return obj
