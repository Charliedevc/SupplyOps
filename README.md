# SupplyOps

**Inventory, purchasing, receiving, and stock-control operations platform.**

SupplyOps is a production-style upgrade of a basic in-memory inventory assignment. It replaces the single-file prototype with a relational data model, authenticated REST API, purchasing workflow, inventory audit trail, demand forecasting, automated tests, Docker, and continuous integration.

![SupplyOps dashboard](assets/dashboard.png)

## Why this project exists

Many inventory demos stop at CRUD. SupplyOps models the operational workflow around inventory:

- A product is sourced from a supplier.
- Low stock creates a replenishment signal.
- A purchase order records the planned replenishment.
- Receiving transactions update the order and inventory balance.
- Every stock change creates a historical movement record.
- Forecasting estimates demand, stockout risk, and a suggested reorder quantity.

The application works fully without an AI service or paid API.

## Features

- PostgreSQL inventory database with SQLite support for lightweight local development
- Product and supplier master data
- Purchase orders with line items and receipt status
- Partial and complete receiving transactions
- Immutable-style historical stock movement records
- Low-stock alerts based on reorder points
- Demand-based reorder recommendations
- Estimated days to stockout
- JWT authentication for protected API operations
- Authenticated operations dashboard
- CSV product import and export
- Interactive OpenAPI documentation
- Unit and integration tests with pytest
- Docker and Docker Compose
- GitHub Actions continuous integration
- Seeded demo environment and sample CSV data

## Technology

`Python` · `FastAPI` · `SQLAlchemy` · `PostgreSQL` · `Pydantic` · `JWT` · `Jinja2` · `Docker` · `pytest` · `GitHub Actions`

## Architecture

```mermaid
flowchart LR
    User[Operations user] --> Dashboard[Jinja dashboard]
    Client[API client] --> API[FastAPI REST API]
    Dashboard --> API
    API --> Auth[JWT authentication]
    API --> Service[Inventory and forecasting services]
    Service --> DB[(PostgreSQL)]
    Service --> Audit[Stock movement audit trail]
    Import[CSV import/export] --> API
```

## Data model

```mermaid
erDiagram
    USER ||--o{ STOCK_MOVEMENT : records
    USER ||--o{ RECEIVING_TRANSACTION : receives
    SUPPLIER ||--o{ PRODUCT : supplies
    SUPPLIER ||--o{ PURCHASE_ORDER : receives
    PRODUCT ||--o{ STOCK_MOVEMENT : has
    PRODUCT ||--o{ PURCHASE_ORDER_ITEM : ordered_as
    PURCHASE_ORDER ||--|{ PURCHASE_ORDER_ITEM : contains
    PURCHASE_ORDER ||--o{ RECEIVING_TRANSACTION : has
    RECEIVING_TRANSACTION ||--|{ RECEIVING_ITEM : contains
    PURCHASE_ORDER_ITEM ||--o{ RECEIVING_ITEM : fulfills
```

## Run with Docker

```bash
cp .env.example .env
docker compose up --build
```

In a second terminal, load the demo data:

```bash
docker compose exec web python -m app.seed
```

Open:

- Dashboard: `http://localhost:8000`
- REST API documentation: `http://localhost:8000/docs`
- Health check: `http://localhost:8000/health`

Demo login:

```text
Username: admin
Password: admin123
```

Change the default credentials and `SECRET_KEY` before using the application outside a local demo.

## Run without Docker

The default configuration uses SQLite when no `DATABASE_URL` is supplied.

```bash
python -m venv .venv

# macOS or Linux
source .venv/bin/activate

# Windows PowerShell
.venv\Scripts\Activate.ps1

pip install -r requirements.txt
python -m app.seed
uvicorn app.main:app --reload
```

## REST API examples

### Get a token

```bash
curl -X POST http://localhost:8000/api/auth/token \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=admin&password=admin123"
```

### Create a product

```bash
curl -X POST http://localhost:8000/api/products \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "sku": "OPS-3001",
    "name": "Warehouse Tablet",
    "unit_cost": 329.00,
    "quantity_on_hand": 12,
    "reorder_point": 5,
    "safety_stock": 2,
    "preferred_supplier_id": 1
  }'
```

### Record an inventory adjustment

```bash
curl -X POST http://localhost:8000/api/inventory/adjustments \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "product_id": 1,
    "quantity_change": -2,
    "note": "Cycle-count correction"
  }'
```

### View reorder recommendations

```bash
curl http://localhost:8000/api/products/reorder-recommendations
```

## Main API routes

| Area | Route | Purpose |
|---|---|---|
| Authentication | `POST /api/auth/token` | Issue a JWT access token |
| Authentication | `GET /api/auth/me` | Return the authenticated user |
| Products | `GET/POST /api/products` | List or create products |
| Products | `GET /api/products/low-stock` | Show current low-stock items |
| Forecasting | `GET /api/products/reorder-recommendations` | Calculate stockout risk and reorder quantity |
| CSV | `POST /api/products/import.csv` | Create or update products from CSV |
| CSV | `GET /api/products/export.csv` | Export the product catalog |
| Suppliers | `GET/POST /api/suppliers` | List or create suppliers |
| Purchasing | `GET/POST /api/purchase-orders` | List or create purchase orders |
| Receiving | `POST /api/purchase-orders/{id}/receive` | Record partial or complete receiving |
| Inventory | `GET /api/inventory/movements` | View historical stock movements |
| Inventory | `POST /api/inventory/adjustments` | Record a controlled stock adjustment |

## Forecasting logic

The current forecasting service intentionally uses an explainable baseline instead of a black-box model:

1. Sum outbound stock movements from the previous 30 days.
2. Calculate average daily demand.
3. Read the preferred supplier's lead time.
4. Estimate days to stockout.
5. Calculate target stock for lead time plus a 14-day review period and safety stock.
6. Recommend the quantity required to reach that target.

This can later be replaced with seasonality-aware forecasting without changing the product or API model.

## CSV format

A ready-to-use example is included at [`sample_data/products.csv`](sample_data/products.csv).

Required columns:

```text
sku,name,unit_cost,quantity_on_hand,reorder_point,safety_stock
```

Optional columns:

```text
description,supplier_name
```

## Tests

```bash
pytest -q
```

The test suite covers:

- Application health
- Authentication
- Product and supplier creation
- Inventory adjustments and low-stock detection
- Purchase-order receiving and automatic inventory updates

GitHub Actions runs the tests automatically on pushes to `main` and on pull requests.

## Project structure

```text
supplyops/
├── app/
│   ├── routers/             # Auth, products, suppliers, inventory, POs, dashboard
│   ├── static/              # Dashboard styling
│   ├── templates/           # Login and operations dashboard
│   ├── auth.py              # Password hashing and JWT handling
│   ├── config.py            # Environment configuration
│   ├── database.py          # SQLAlchemy engine and sessions
│   ├── main.py              # FastAPI application
│   ├── models.py            # Relational database model
│   ├── schemas.py           # Request and response contracts
│   ├── seed.py              # Demo dataset
│   └── services.py          # Stock movement and forecasting logic
├── tests/                   # Pytest test suite
├── sample_data/             # CSV import example
├── .github/workflows/ci.yml # Continuous integration
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```

## Security notes

- Passwords are stored using PBKDF2-HMAC-SHA256 with a unique salt.
- Protected API changes require a bearer token.
- The dashboard token is stored in an HTTP-only cookie.
- Inventory balance changes are routed through stock movement records.
- Production deployment should use HTTPS, a strong secret, managed database credentials, and a reverse proxy or platform load balancer.

## Roadmap

- Role-based permissions for viewer, warehouse operator, buyer, and administrator
- Approval workflow for high-value purchase orders
- Cycle-count scheduling and variance reporting
- Supplier performance scorecards
- Forecast evaluation against historical demand
- Optional AI explanations for unusual stock movement, isolated behind a feature flag

## License

MIT
