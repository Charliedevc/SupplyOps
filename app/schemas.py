from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(ORMModel):
    id: int
    username: str
    is_active: bool


class SupplierBase(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    contact_email: EmailStr | None = None
    phone: str | None = None
    lead_time_days: int = Field(default=7, ge=0, le=365)


class SupplierCreate(SupplierBase):
    pass


class SupplierOut(SupplierBase, ORMModel):
    id: int
    created_at: datetime


class ProductBase(BaseModel):
    sku: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=2, max_length=180)
    description: str | None = None
    unit_cost: Decimal = Field(default=0, ge=0)
    quantity_on_hand: int = Field(default=0, ge=0)
    reorder_point: int = Field(default=0, ge=0)
    safety_stock: int = Field(default=0, ge=0)
    preferred_supplier_id: int | None = None


class ProductCreate(ProductBase):
    pass


class ProductUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    unit_cost: Decimal | None = Field(default=None, ge=0)
    reorder_point: int | None = Field(default=None, ge=0)
    safety_stock: int | None = Field(default=None, ge=0)
    preferred_supplier_id: int | None = None


class ProductOut(ProductBase, ORMModel):
    id: int
    created_at: datetime
    updated_at: datetime


class POItemCreate(BaseModel):
    product_id: int
    quantity_ordered: int = Field(gt=0)
    unit_cost: Decimal = Field(gt=0)


class PurchaseOrderCreate(BaseModel):
    po_number: str = Field(min_length=2, max_length=80)
    supplier_id: int
    status: str = "OPEN"
    expected_at: datetime | None = None
    notes: str | None = None
    items: list[POItemCreate] = Field(min_length=1)


class POItemOut(ORMModel):
    id: int
    product_id: int
    quantity_ordered: int
    quantity_received: int
    unit_cost: Decimal


class PurchaseOrderOut(ORMModel):
    id: int
    po_number: str
    supplier_id: int
    status: str
    ordered_at: datetime | None
    expected_at: datetime | None
    received_at: datetime | None
    notes: str | None
    created_at: datetime
    items: list[POItemOut]


class ReceiveItem(BaseModel):
    po_item_id: int
    quantity_received: int = Field(gt=0)


class ReceiveRequest(BaseModel):
    items: list[ReceiveItem] = Field(min_length=1)
    note: str | None = None


class StockAdjustment(BaseModel):
    product_id: int
    quantity_change: int
    note: str = Field(min_length=3)


class StockMovementOut(ORMModel):
    id: int
    product_id: int
    user_id: int | None
    movement_type: str
    quantity_change: int
    balance_after: int
    reference_type: str | None
    reference_id: str | None
    note: str | None
    created_at: datetime


class ForecastOut(BaseModel):
    product_id: int
    sku: str
    product_name: str
    average_daily_demand: float
    days_to_stockout: float | None
    lead_time_days: int
    suggested_reorder_quantity: int
    status: str
