from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.auth import get_current_user
from app.database import get_db
from app.models import Product, PurchaseOrder, PurchaseOrderItem, ReceivingItem, ReceivingTransaction, Supplier, User
from app.schemas import PurchaseOrderCreate, PurchaseOrderOut, ReceiveRequest
from app.services import record_stock_movement

router = APIRouter(prefix="/api/purchase-orders", tags=["purchase orders"])


@router.get("", response_model=list[PurchaseOrderOut])
def list_purchase_orders(db: Session = Depends(get_db)):
    query = select(PurchaseOrder).options(selectinload(PurchaseOrder.items)).order_by(PurchaseOrder.created_at.desc())
    return list(db.scalars(query))


@router.post("", response_model=PurchaseOrderOut, status_code=status.HTTP_201_CREATED)
def create_purchase_order(
    payload: PurchaseOrderCreate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    if db.scalar(select(PurchaseOrder).where(PurchaseOrder.po_number == payload.po_number)):
        raise HTTPException(status_code=409, detail="PO number already exists")
    if not db.get(Supplier, payload.supplier_id):
        raise HTTPException(status_code=404, detail="Supplier not found")

    po = PurchaseOrder(
        po_number=payload.po_number,
        supplier_id=payload.supplier_id,
        status=payload.status,
        ordered_at=datetime.now(timezone.utc),
        expected_at=payload.expected_at,
        notes=payload.notes,
    )
    db.add(po)
    db.flush()
    for item in payload.items:
        if not db.get(Product, item.product_id):
            db.rollback()
            raise HTTPException(status_code=404, detail=f"Product {item.product_id} not found")
        db.add(PurchaseOrderItem(purchase_order=po, **item.model_dump()))
    db.commit()
    return db.scalar(select(PurchaseOrder).options(selectinload(PurchaseOrder.items)).where(PurchaseOrder.id == po.id))


@router.post("/{po_id}/receive", response_model=PurchaseOrderOut)
def receive_purchase_order(
    po_id: int,
    payload: ReceiveRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    po = db.scalar(
        select(PurchaseOrder)
        .options(selectinload(PurchaseOrder.items).selectinload(PurchaseOrderItem.product))
        .where(PurchaseOrder.id == po_id)
    )
    if not po:
        raise HTTPException(status_code=404, detail="Purchase order not found")

    items_by_id = {item.id: item for item in po.items}
    receipt = ReceivingTransaction(purchase_order=po, received_by=user, note=payload.note)
    db.add(receipt)
    db.flush()

    try:
        for received in payload.items:
            po_item = items_by_id.get(received.po_item_id)
            if not po_item:
                raise HTTPException(status_code=400, detail=f"PO item {received.po_item_id} does not belong to this PO")
            remaining = po_item.quantity_ordered - po_item.quantity_received
            if received.quantity_received > remaining:
                raise HTTPException(status_code=400, detail=f"Cannot receive more than remaining quantity for item {po_item.id}")

            po_item.quantity_received += received.quantity_received
            db.add(ReceivingItem(transaction=receipt, po_item=po_item, quantity_received=received.quantity_received))
            record_stock_movement(
                db,
                product=po_item.product,
                quantity_change=received.quantity_received,
                movement_type="RECEIPT",
                user=user,
                reference_type="PURCHASE_ORDER",
                reference_id=po.po_number,
                note=payload.note,
            )

        if all(item.quantity_received == item.quantity_ordered for item in po.items):
            po.status = "RECEIVED"
            po.received_at = datetime.now(timezone.utc)
        else:
            po.status = "PARTIALLY_RECEIVED"
        db.commit()
    except Exception:
        db.rollback()
        raise

    return db.scalar(select(PurchaseOrder).options(selectinload(PurchaseOrder.items)).where(PurchaseOrder.id == po.id))
