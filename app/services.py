import math
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Product, StockMovement, User


def record_stock_movement(
    db: Session,
    *,
    product: Product,
    quantity_change: int,
    movement_type: str,
    user: User | None,
    reference_type: str | None = None,
    reference_id: str | None = None,
    note: str | None = None,
) -> StockMovement:
    new_balance = product.quantity_on_hand + quantity_change
    if new_balance < 0:
        raise ValueError("Movement would make stock negative")

    product.quantity_on_hand = new_balance
    movement = StockMovement(
        product=product,
        user=user,
        movement_type=movement_type,
        quantity_change=quantity_change,
        balance_after=new_balance,
        reference_type=reference_type,
        reference_id=reference_id,
        note=note,
    )
    db.add(movement)
    return movement


def forecast_product(db: Session, product: Product, lookback_days: int = 30, review_period_days: int = 14) -> dict:
    cutoff = datetime.now(timezone.utc) - timedelta(days=lookback_days)
    outbound_total = db.scalar(
        select(func.coalesce(func.sum(func.abs(StockMovement.quantity_change)), 0)).where(
            StockMovement.product_id == product.id,
            StockMovement.quantity_change < 0,
            StockMovement.created_at >= cutoff,
        )
    ) or 0

    average_daily_demand = float(outbound_total) / lookback_days
    lead_time_days = product.preferred_supplier.lead_time_days if product.preferred_supplier else 7
    days_to_stockout = None if average_daily_demand == 0 else round(product.quantity_on_hand / average_daily_demand, 1)
    target_stock = average_daily_demand * (lead_time_days + review_period_days) + product.safety_stock
    suggested_reorder_quantity = max(0, math.ceil(target_stock - product.quantity_on_hand))

    if product.quantity_on_hand <= product.reorder_point:
        status = "REORDER_NOW"
    elif days_to_stockout is not None and days_to_stockout <= lead_time_days:
        status = "AT_RISK"
    else:
        status = "HEALTHY"

    return {
        "product_id": product.id,
        "sku": product.sku,
        "product_name": product.name,
        "average_daily_demand": round(average_daily_demand, 2),
        "days_to_stockout": days_to_stockout,
        "lead_time_days": lead_time_days,
        "suggested_reorder_quantity": suggested_reorder_quantity,
        "status": status,
    }
