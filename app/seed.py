from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select

from app.auth import hash_password
from app.config import settings
from app.database import SessionLocal, init_db
from app.models import Product, PurchaseOrder, PurchaseOrderItem, StockMovement, Supplier, User


def seed() -> None:
    init_db()
    db = SessionLocal()
    try:
        admin = db.scalar(select(User).where(User.username == settings.default_admin_username))
        if not admin:
            admin = User(username=settings.default_admin_username, password_hash=hash_password(settings.default_admin_password))
            db.add(admin)
            db.flush()

        if db.scalar(select(Product).limit(1)):
            print("Seed skipped: products already exist.")
            return

        suppliers = [
            Supplier(name="NorthStar Industrial", contact_email="orders@northstar.example", lead_time_days=5),
            Supplier(name="Metro Packaging", contact_email="sales@metropack.example", lead_time_days=9),
            Supplier(name="Apex Components", contact_email="supply@apex.example", lead_time_days=14),
        ]
        db.add_all(suppliers)
        db.flush()

        products = [
            Product(sku="OPS-1001", name="Thermal Label Roll", description="4 x 6 shipping labels", unit_cost=Decimal("18.50"), quantity_on_hand=28, reorder_point=35, safety_stock=15, preferred_supplier=suppliers[1]),
            Product(sku="OPS-1002", name="Barcode Scanner", description="USB handheld scanner", unit_cost=Decimal("74.99"), quantity_on_hand=42, reorder_point=10, safety_stock=5, preferred_supplier=suppliers[2]),
            Product(sku="OPS-1003", name="Packing Tape Case", description="36 rolls per case", unit_cost=Decimal("62.00"), quantity_on_hand=14, reorder_point=18, safety_stock=8, preferred_supplier=suppliers[1]),
            Product(sku="OPS-1004", name="Safety Gloves", description="Nitrile gloves, 100 count", unit_cost=Decimal("11.25"), quantity_on_hand=96, reorder_point=40, safety_stock=20, preferred_supplier=suppliers[0]),
            Product(sku="OPS-1005", name="Pallet Wrap", description="Industrial stretch film", unit_cost=Decimal("21.75"), quantity_on_hand=8, reorder_point=12, safety_stock=6, preferred_supplier=suppliers[0]),
            Product(sku="OPS-1006", name="RFID Asset Tag", description="Tamper-evident RFID tag", unit_cost=Decimal("3.80"), quantity_on_hand=160, reorder_point=75, safety_stock=30, preferred_supplier=suppliers[2]),
        ]
        db.add_all(products)
        db.flush()

        now = datetime.now(timezone.utc)
        demand_pattern = {
            "OPS-1001": [8, 6, 9, 7],
            "OPS-1003": [4, 5, 3, 6],
            "OPS-1005": [3, 4, 2, 5],
            "OPS-1006": [12, 8, 15, 10],
        }
        for product in products:
            opening_balance = product.quantity_on_hand + sum(demand_pattern.get(product.sku, []))
            db.add(StockMovement(product=product, user=admin, movement_type="OPENING_BALANCE", quantity_change=opening_balance, balance_after=opening_balance, note="Demo opening balance", created_at=now - timedelta(days=35)))
            running = opening_balance
            for index, quantity in enumerate(demand_pattern.get(product.sku, [])):
                running -= quantity
                db.add(StockMovement(product=product, user=admin, movement_type="ISSUE", quantity_change=-quantity, balance_after=running, note="Demo outbound demand", created_at=now - timedelta(days=21 - index * 5)))

        po = PurchaseOrder(
            po_number="PO-2026-0017",
            supplier=suppliers[1],
            status="OPEN",
            ordered_at=now - timedelta(days=2),
            expected_at=now + timedelta(days=7),
            notes="Replenishment for packing materials",
        )
        db.add(po)
        db.flush()
        db.add_all([
            PurchaseOrderItem(purchase_order=po, product=products[0], quantity_ordered=75, unit_cost=Decimal("17.90")),
            PurchaseOrderItem(purchase_order=po, product=products[2], quantity_ordered=40, unit_cost=Decimal("59.50")),
        ])
        db.commit()
        print(f"Seed complete. Login: {settings.default_admin_username} / {settings.default_admin_password}")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
