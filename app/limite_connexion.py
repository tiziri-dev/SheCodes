"""Limite les essais de connexion : 5 echecs, puis 5 minutes d'attente.

Le compteur est garde en memoire : il convient a un seul processus Uvicorn
(notre deploiement) et repart a zero au redemarrage de l'application.
"""

from threading import Lock
import time

MAX_ECHECS = 5
DUREE_BLOCAGE = 5 * 60  # secondes

_echecs: dict[tuple[str, str], list[float]] = {}
_verrou = Lock()


def _recents(cle, maintenant):
    return [t for t in _echecs.get(cle, []) if maintenant - t < DUREE_BLOCAGE]


def secondes_restantes(ip: str, email: str) -> int:
    """Retourne 0 si un essai est permis, sinon le temps d'attente."""
    maintenant = time.monotonic()
    with _verrou:
        essais = _recents((ip, email), maintenant)
    if len(essais) < MAX_ECHECS:
        return 0
    return max(1, int(DUREE_BLOCAGE - (maintenant - essais[-1])))


def noter_echec(ip: str, email: str) -> None:
    maintenant = time.monotonic()
    with _verrou:
        # Oublier les anciens essais pour ne pas remplir la memoire.
        for cle in list(_echecs):
            if not _recents(cle, maintenant):
                del _echecs[cle]
        _echecs[(ip, email)] = _recents((ip, email), maintenant) + [maintenant]


def effacer_echecs(ip: str, email: str) -> None:
    with _verrou:
        _echecs.pop((ip, email), None)


def reinitialiser() -> None:
    """Utilise par les tests."""
    with _verrou:
        _echecs.clear()
