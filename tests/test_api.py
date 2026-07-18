def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_authentication(client):
    response = client.post("/api/auth/token", data={"username": "admin", "password": "admin123"})
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"


def test_create_product_and_adjust_inventory(client, auth_headers):
    supplier = client.post(
        "/api/suppliers",
        headers=auth_headers,
        json={"name": "Test Supplier", "lead_time_days": 6},
    )
    assert supplier.status_code == 201

    product = client.post(
        "/api/products",
        headers=auth_headers,
        json={
            "sku": "TEST-001",
            "name": "Test Product",
            "unit_cost": "12.50",
            "quantity_on_hand": 10,
            "reorder_point": 8,
            "safety_stock": 3,
            "preferred_supplier_id": supplier.json()["id"],
        },
    )
    assert product.status_code == 201
    product_id = product.json()["id"]

    adjustment = client.post(
        "/api/inventory/adjustments",
        headers=auth_headers,
        json={"product_id": product_id, "quantity_change": -4, "note": "Cycle count correction"},
    )
    assert adjustment.status_code == 201
    assert adjustment.json()["balance_after"] == 6

    low_stock = client.get("/api/products/low-stock")
    assert any(row["sku"] == "TEST-001" for row in low_stock.json())


def test_purchase_order_receiving_updates_stock(client, auth_headers):
    supplier = client.post("/api/suppliers", headers=auth_headers, json={"name": "Receiving Supplier", "lead_time_days": 4}).json()
    product = client.post(
        "/api/products",
        headers=auth_headers,
        json={"sku": "RCV-001", "name": "Receiving Product", "unit_cost": "5.00", "quantity_on_hand": 2, "reorder_point": 5, "safety_stock": 2, "preferred_supplier_id": supplier["id"]},
    ).json()

    po_response = client.post(
        "/api/purchase-orders",
        headers=auth_headers,
        json={"po_number": "PO-TEST-001", "supplier_id": supplier["id"], "items": [{"product_id": product["id"], "quantity_ordered": 20, "unit_cost": "4.75"}]},
    )
    assert po_response.status_code == 201
    po = po_response.json()

    receipt = client.post(
        f"/api/purchase-orders/{po['id']}/receive",
        headers=auth_headers,
        json={"items": [{"po_item_id": po["items"][0]["id"], "quantity_received": 20}], "note": "Dock receipt"},
    )
    assert receipt.status_code == 200
    assert receipt.json()["status"] == "RECEIVED"

    refreshed = client.get(f"/api/products/{product['id']}").json()
    assert refreshed["quantity_on_hand"] == 22
