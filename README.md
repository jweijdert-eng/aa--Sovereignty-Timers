# Sovereignty Structures Timer

Toont de **sovereignty-structuren** (IHUB/TCU) van één EVE-regio met hun
**kwetsbaarheidstimers**, **ADM** en actieve **aanvallen** — de dotlan
`#vulnerable`-weergave, maar in Alliance Auth. Default-regio: **Cobalt Edge**.

Alle data komt uit **publieke** ESI-endpoints (geen token, geen scopes):

- `/sovereignty/structures/` — elke IHUB/TCU met eigenaar, ADM
  (`vulnerability_occupancy_level`) en het kwetsbaarheidsvenster.
- `/sovereignty/campaigns/` — actieve aanvallen met verdediger/aanvaller-scores.
- `/universe/regions|constellations|systems` — om tot de systemen van de regio
  te komen en namen/security te vinden (lang gecached, want statisch).

## Weergave

Per structuur: status (veilig / **kwetsbaar** / **onder aanval**), aftellende
tijd tot het volgende venster, systeem (met security-kleur, link naar dotlan),
type, eigenaar-alliantie, ADM en — bij een aanval — een score-balk. Filters voor
*Alles / Kwetsbaar / Onder aanval*. De sov-status wordt 5 minuten gecached; ↻
haalt verse data.

## Installatie

```bash
pip install -e .
```

Voeg `sovtimer` toe aan `INSTALLED_APPS`, draai `migrate`, en geef leden het
recht `sovtimer.basic_access` (bekijken). De regio stel je in via het
admin-paneel → Sovereignty Timer → Instellingen (`sovtimer.manage_settings`).
