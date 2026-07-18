from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import init_db
from app.routers import auth, dashboard, inventory, products, purchase_orders, suppliers


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Inventory, purchasing, receiving, forecasting, and stock-control platform.",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory="app/static"), name="static")
app.include_router(auth.router)
app.include_router(suppliers.router)
app.include_router(products.router)
app.include_router(inventory.router)
app.include_router(purchase_orders.router)
app.include_router(dashboard.router)


@app.get("/health", tags=["system"])
def health():
    return {"status": "ok", "service": settings.app_name}
