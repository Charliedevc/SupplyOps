from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import Product, StockMovement, User
from app.schemas import StockAdjustment, StockMovementOut
from app.services import record_stock_movement

router = APIRouter(prefix="/api/inventory", tags=["inventory"])


@router.get("/movements", response_model=list[StockMovementOut])
def movements(product_id: int | None = None, limit: int = 100, db: Session = Depends(get_db)):
    query = select(StockMovement).order_by(StockMovement.created_at.desc()).limit(min(limit, 500))
    if product_id:
        query = query.where(StockMovement.product_id == product_id)
    return list(db.scalars(query))


@router.post("/adjustments", response_model=StockMovementOut, status_code=status.HTTP_201_CREATED)
def adjust_stock(
    payload: StockAdjustment,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    product = db.get(Product, payload.product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    try:
        movement = record_stock_movement(
            db,
            product=product,
            quantity_change=payload.quantity_change,
            movement_type="ADJUSTMENT",
            user=user,
            note=payload.note,
        )
        db.commit()
        db.refresh(movement)
        return movement
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc
