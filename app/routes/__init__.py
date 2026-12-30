"""Regroupement des routeurs metiers de SheCodes."""

from fastapi import APIRouter


def creer_routeur_metier() -> APIRouter:
    """Retourne le routeur contenant toutes les routes /api.

    Les imports sont effectues lors de l'assemblage pour que
    l'import de routes/auth.py reste independant des routes metiers.
    """
    from app.routes.admin import router as admin_router
    from app.routes.consultation import router as consultation_router
    from app.routes.dashboard import router as dashboard_router
    from app.routes.referentiels import router as referentiels_router
    from app.routes.seances import router as seances_router
    from app.routes.versions import router as versions_router

    router = APIRouter()
    router.include_router(referentiels_router)
    router.include_router(seances_router)
    router.include_router(versions_router)
    router.include_router(consultation_router)
    router.include_router(dashboard_router)
    router.include_router(admin_router)
    return router


__all__ = ["creer_routeur_metier"]
