import csv
import io
from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.auth import get_current_user
from app.database import get_db
from app.models import Product, StockMovement, Supplier, User
from app.schemas import ForecastOut, ProductCreate, ProductOut, ProductUpdate
from app.services import forecast_product

router = APIRouter(prefix="/api/products", tags=["products"])


@router.get("", response_model=list[ProductOut])
def list_products(db: Session = Depends(get_db)):
    return list(db.scalars(select(Product).order_by(Product.name)))


@router.get("/low-stock", response_model=list[ProductOut])
def low_stock(db: Session = Depends(get_db)):
    return list(db.scalars(select(Product).where(Product.quantity_on_hand <= Product.reorder_point).order_by(Product.quantity_on_hand)))


@router.get("/reorder-recommendations", response_model=list[ForecastOut])
def reorder_recommendations(db: Session = Depends(get_db)):
    products = db.scalars(select(Product).options(selectinload(Product.preferred_supplier))).all()
    recommendations = [forecast_product(db, product) for product in products]
    return sorted(recommendations, key=lambda row: (row["status"] == "HEALTHY", -row["suggested_reorder_quantity"]))


@router.get("/export.csv")
def export_products(db: Session = Depends(get_db)):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["sku", "name", "description", "unit_cost", "quantity_on_hand", "reorder_point", "safety_stock", "supplier_name"])
    products = db.scalars(select(Product).options(selectinload(Product.preferred_supplier)).order_by(Product.sku)).all()
    for product in products:
        writer.writerow([
            product.sku,
            product.name,
            product.description or "",
            product.unit_cost,
            product.quantity_on_hand,
            product.reorder_point,
            product.safety_stock,
            product.preferred_supplier.name if product.preferred_supplier else "",
        ])
    output.seek(0)
    return StreamingResponse(iter([output.getvalue()]), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=supplyops-products.csv"})


@router.post("/import.csv")
def import_products(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Upload a CSV file")
    try:
        content = file.file.read().decode("utf-8-sig")
        rows = csv.DictReader(io.StringIO(content))
        required = {"sku", "name", "unit_cost", "quantity_on_hand", "reorder_point", "safety_stock"}
        if not rows.fieldnames or not required.issubset(set(rows.fieldnames)):
            raise HTTPException(status_code=400, detail=f"CSV requires columns: {', '.join(sorted(required))}")

        created = updated = 0
        for row in rows:
            supplier = None
            supplier_name = (row.get("supplier_name") or "").strip()
            if supplier_name:
                supplier = db.scalar(select(Supplier).where(Supplier.name == supplier_name))
                if not supplier:
                    supplier = Supplier(name=supplier_name)
                    db.add(supplier)
                    db.flush()

            product = db.scalar(select(Product).where(Product.sku == row["sku"].strip()))
            parsed = {
                "name": row["name"].strip(),
                "description": (row.get("description") or "").strip() or None,
                "unit_cost": Decimal(row["unit_cost"]),
                "quantity_on_hand": int(row["quantity_on_hand"]),
                "reorder_point": int(row["reorder_point"]),
                "safety_stock": int(row["safety_stock"]),
                "preferred_supplier_id": supplier.id if supplier else None,
            }
            if product:
                old_balance = product.quantity_on_hand
                for key, value in parsed.items():
                    setattr(product, key, value)
                if old_balance != product.quantity_on_hand:
                    db.add(StockMovement(
                        product=product,
                        user=user,
                        movement_type="CSV_IMPORT",
                        quantity_change=product.quantity_on_hand - old_balance,
                        balance_after=product.quantity_on_hand,
                        reference_type="CSV",
                        reference_id=file.filename,
                        note="Balance updated through CSV import",
                    ))
                updated += 1
            else:
                product = Product(sku=row["sku"].strip(), **parsed)
                db.add(product)
                db.flush()
                db.add(StockMovement(
                    product=product,
                    user=user,
                    movement_type="OPENING_BALANCE",
                    quantity_change=product.quantity_on_hand,
                    balance_after=product.quantity_on_hand,
                    reference_type="CSV",
                    reference_id=file.filename,
                    note="Product created through CSV import",
                ))
                created += 1
        db.commit()
        return {"created": created, "updated": updated}
    except (UnicodeDecodeError, ValueError, InvalidOperation) as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Invalid CSV data: {exc}") from exc


@router.post("", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
def create_product(
    payload: ProductCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if db.scalar(select(Product).where(Product.sku == payload.sku)):
        raise HTTPException(status_code=409, detail="SKU already exists")
    if payload.preferred_supplier_id and not db.get(Supplier, payload.preferred_supplier_id):
        raise HTTPException(status_code=404, detail="Supplier not found")

    product = Product(**payload.model_dump())
    db.add(product)
    db.flush()
    db.add(StockMovement(
        product=product,
        user=user,
        movement_type="OPENING_BALANCE",
        quantity_change=product.quantity_on_hand,
        balance_after=product.quantity_on_hand,
        note="Product created",
    ))
    db.commit()
    db.refresh(product)
    return product


@router.get("/{product_id}", response_model=ProductOut)
def get_product(product_id: int, db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


@router.patch("/{product_id}", response_model=ProductOut)
def update_product(
    product_id: int,
    payload: ProductUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(product, key, value)
    db.commit()
    db.refresh(product)
    return product
