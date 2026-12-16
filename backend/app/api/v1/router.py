from fastapi import APIRouter

from app.api.v1.health import router as health_router
from app.modules.admin import router as admin_router
from app.modules.auth import router as auth_router
from app.modules.categories import router as categories_router
from app.modules.chat import router as chat_router
from app.modules.delivery import router as delivery_router
from app.modules.evidence_disputes import (
    disputes_router,
    evidence_router,
    reviews_router,
)
from app.modules.handovers import router as handovers_router
from app.modules.listings import router as listings_router
from app.modules.location import router as location_router
from app.modules.memberships import router as memberships_router
from app.modules.notifications import router as notifications_router
from app.modules.rentals import negotiations_router, rentals_router
from app.modules.users import router as users_router
from app.modules.verifications import router as verifications_router

api_v1_router = APIRouter()
api_v1_router.include_router(health_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(users_router)
api_v1_router.include_router(verifications_router)
api_v1_router.include_router(memberships_router)
api_v1_router.include_router(categories_router)
api_v1_router.include_router(listings_router)
api_v1_router.include_router(location_router)
api_v1_router.include_router(negotiations_router)
api_v1_router.include_router(rentals_router)
api_v1_router.include_router(delivery_router)
api_v1_router.include_router(chat_router)
api_v1_router.include_router(notifications_router)
api_v1_router.include_router(handovers_router)
api_v1_router.include_router(evidence_router)
api_v1_router.include_router(reviews_router)
api_v1_router.include_router(disputes_router)
api_v1_router.include_router(admin_router)
