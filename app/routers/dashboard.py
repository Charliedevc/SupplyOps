from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.auth import authenticate_user, create_access_token, get_dashboard_user
from app.database import get_db
from app.models import Product, PurchaseOrder, StockMovement
from app.services import forecast_product

router = APIRouter(tags=["dashboard"])
templates = Jinja2Templates(directory="app/templates")


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    return templates.TemplateResponse(request=request, name="login.html", context={"error": None})


@router.post("/login", response_class=HTMLResponse)
def login_action(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    user = authenticate_user(db, username, password)
    if not user:
        return templates.TemplateResponse(request=request, name="login.html", context={"error": "Invalid username or password"}, status_code=401)
    response = RedirectResponse(url="/", status_code=303)
    response.set_cookie("supplyops_token", create_access_token(user.username), httponly=True, samesite="lax")
    return response


@router.get("/logout")
def logout():
    response = RedirectResponse(url="/login", status_code=303)
    response.delete_cookie("supplyops_token")
    return response


@router.get("/", response_class=HTMLResponse)
def dashboard(request: Request, db: Session = Depends(get_db)):
    user = get_dashboard_user(request, db)
    if not user:
        return RedirectResponse(url="/login", status_code=303)

    products = db.scalars(select(Product).options(selectinload(Product.preferred_supplier)).order_by(Product.name)).all()
    low_stock = [product for product in products if product.quantity_on_hand <= product.reorder_point]
    recommendations = [forecast_product(db, product) for product in products]
    recommendations.sort(key=lambda item: (item["status"] == "HEALTHY", -item["suggested_reorder_quantity"]))
    open_pos = db.scalar(select(func.count()).select_from(PurchaseOrder).where(PurchaseOrder.status.in_(["OPEN", "PARTIALLY_RECEIVED"]))) or 0
    inventory_value = sum(float(product.unit_cost) * product.quantity_on_hand for product in products)
    recent_movements = db.scalars(select(StockMovement).options(selectinload(StockMovement.product)).order_by(StockMovement.created_at.desc()).limit(10)).all()

    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            "user": user,
            "products": products,
            "low_stock": low_stock,
            "recommendations": recommendations[:8],
            "open_pos": open_pos,
            "inventory_value": inventory_value,
            "recent_movements": recent_movements,
        },
    )
