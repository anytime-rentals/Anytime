import math
from typing import Protocol
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import DeliveryPricingMode, FulfillmentMode
from app.core.exceptions import AnytimeError
from app.models import DeliveryPricingConfig, Item
from app.modules.listings.service import haversine_km
from app.schemas import DeliveryPricingConfigOut, DeliveryQuoteOut


class DistanceProviderProtocol(Protocol):
    """Provider interface for estimating route distance between item and dropoff."""

    def estimate_distance_km(
        self,
        *,
        origin_lat: float,
        origin_lng: float,
        dest_lat: float,
        dest_lng: float,
    ) -> float: ...


class HaversineDistanceProvider:
    """Development fallback distance estimator using great-circle Haversine math."""

    def estimate_distance_km(
        self,
        *,
        origin_lat: float,
        origin_lng: float,
        dest_lat: float,
        dest_lng: float,
    ) -> float:
        return haversine_km(origin_lat, origin_lng, dest_lat, dest_lng)


_default_distance_provider: DistanceProviderProtocol = HaversineDistanceProvider()


def serialize_pricing_config(cfg: DeliveryPricingConfig) -> DeliveryPricingConfigOut:
    """Serialize DeliveryPricingConfig ORM model."""
    return DeliveryPricingConfigOut(
        id=cfg.id,
        code=cfg.code,
        name=cfg.name,
        city=cfg.city,
        currency=cfg.currency,
        pricing_mode=DeliveryPricingMode(cfg.pricing_mode),
        base_pickup_fee_paise=cfg.base_pickup_fee_paise,
        base_return_fee_paise=cfg.base_return_fee_paise,
        per_km_rate_paise=cfg.per_km_rate_paise,
        min_fee_paise=cfg.min_fee_paise,
        is_default=cfg.is_default,
        is_active=cfg.is_active,
    )


def resolve_pricing_config(
    db: Session,
    *,
    city: str | None = None,
) -> DeliveryPricingConfig:
    """Select active city-specific pricing rule or global DB default."""
    if city:
        city_rule = db.scalar(
            select(DeliveryPricingConfig).where(
                DeliveryPricingConfig.is_active.is_(True),
                DeliveryPricingConfig.city.ilike(city.strip()),
            )
        )
        if city_rule is not None:
            return city_rule

    default_rule = db.scalar(
        select(DeliveryPricingConfig).where(
            DeliveryPricingConfig.is_active.is_(True),
            DeliveryPricingConfig.is_default.is_(True),
        )
    )
    if default_rule is None:
        default_rule = db.scalar(
            select(DeliveryPricingConfig).where(DeliveryPricingConfig.is_active.is_(True))
        )
    if default_rule is None:
        raise AnytimeError(
            code="DELIVERY_PRICING_NOT_CONFIGURED",
            message="No active delivery pricing configuration exists.",
            status_code=503,
        )
    return default_rule


def _compute_leg_fee(
    *,
    base_fee_paise: int,
    config: DeliveryPricingConfig,
    distance_km: float | None,
) -> int:
    if (
        config.pricing_mode == DeliveryPricingMode.DISTANCE.value
        and distance_km is not None
    ):
        billable_km = max(0, math.ceil(distance_km))
        computed = base_fee_paise + billable_km * config.per_km_rate_paise
        return max(config.min_fee_paise, computed)
    return max(config.min_fee_paise, base_fee_paise)


def calculate_delivery_quote(
    db: Session,
    *,
    item: Item,
    pickup_mode: FulfillmentMode,
    return_mode: FulfillmentMode,
    delivery_lat: float | None = None,
    delivery_lng: float | None = None,
    distance_provider: DistanceProviderProtocol = _default_distance_provider,
) -> DeliveryQuoteOut:
    """Calculate separate pickup and return delivery fees from DB configuration."""
    config = resolve_pricing_config(db, city=item.city)

    distance_km: float | None = None
    if delivery_lat is not None and delivery_lng is not None:
        distance_km = round(
            distance_provider.estimate_distance_km(
                origin_lat=item.latitude,
                origin_lng=item.longitude,
                dest_lat=delivery_lat,
                dest_lng=delivery_lng,
            ),
            2,
        )

    pickup_fee = (
        _compute_leg_fee(
            base_fee_paise=config.base_pickup_fee_paise,
            config=config,
            distance_km=distance_km,
        )
        if pickup_mode == FulfillmentMode.DELIVERY
        else 0
    )
    return_fee = (
        _compute_leg_fee(
            base_fee_paise=config.base_return_fee_paise,
            config=config,
            distance_km=distance_km,
        )
        if return_mode == FulfillmentMode.DELIVERY
        else 0
    )

    return DeliveryQuoteOut(
        item_id=item.id,
        pricing_rule_code=config.code,
        currency=config.currency,
        pricing_mode=DeliveryPricingMode(config.pricing_mode),
        estimated_distance_km=distance_km,
        pickup_delivery_fee_paise=pickup_fee,
        return_delivery_fee_paise=return_fee,
        total_delivery_fee_paise=pickup_fee + return_fee,
    )


def get_delivery_quote_for_item_id(
    db: Session,
    *,
    item_id: UUID,
    pickup_mode: FulfillmentMode,
    return_mode: FulfillmentMode,
    delivery_lat: float | None = None,
    delivery_lng: float | None = None,
) -> DeliveryQuoteOut:
    """Public/participant fee quote lookup prior to rental negotiation confirmation."""
    if (delivery_lat is None) != (delivery_lng is None):
        raise AnytimeError(
            code="VALIDATION_ERROR",
            message="Both delivery_lat and delivery_lng must be supplied together.",
            status_code=422,
        )
    item = db.scalar(select(Item).where(Item.id == item_id))
    if item is None or not item.is_active:
        raise AnytimeError(
            code="ITEM_NOT_FOUND",
            message="Rental item was not found or is inactive.",
            status_code=404,
        )
    return calculate_delivery_quote(
        db,
        item=item,
        pickup_mode=pickup_mode,
        return_mode=return_mode,
        delivery_lat=delivery_lat,
        delivery_lng=delivery_lng,
    )
