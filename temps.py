"""Dates : enregistrées en UTC (« 2026-12-24T21:44:00Z »), affichées et comptées à l'heure de Paris.
Le serveur de Render est à l'heure UTC : sans cela, tout s'affiche avec 1 ou 2 heures de retard."""
import datetime as dt
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

try:
    PARIS = ZoneInfo("Europe/Paris")
except ZoneInfoNotFoundError:   # Windows sans le paquet tzdata : heure de l'ordinateur
    PARIS = None


def maintenant():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def aujourdhui():
    return dt.datetime.now(PARIS).date()


def en_utc(iso):
    """Ancienne date enregistrée sans fuseau (heure du serveur) -> UTC."""
    if not iso or iso.endswith("Z"):
        return iso
    return dt.datetime.fromisoformat(iso).astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def jour(iso):
    """Jour (heure de Paris) d'une date enregistrée, « 2026-12-24 »."""
    if not iso:
        return ""
    return dt.datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(PARIS).date().isoformat()
