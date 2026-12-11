"""API tests. Seed data reminder (see seed.sql):
  customer 1 owns recipients 1 and 2; customer 2 owns recipient 3;
  customer 3 owns recipients 4 and 5; customer 4 has no transfers.
  transfer 1 is PAID, transfer 3 is PENDING, transfer 7 is CANCELLED.
"""

import pytest


# ------------------------------------------------------------------ health

def test_health_ok(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_reports_database_down(client, monkeypatch):
    monkeypatch.setenv("DB_PORT", "1")  # nothing listens on port 1
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json()["status"] == "error"


# ------------------------------------------------------------------ POST /transfers

def test_create_transfer(client):
    response = client.post("/transfers", json={"customerId": 1, "recipientId": 2, "amount": 100})
    assert response.status_code == 201
    body = response.json()
    assert body["customerId"] == 1
    assert body["recipientId"] == 2
    assert body["amount"] == "100.00"
    assert body["fee"] == "3.00"
    assert body["total"] == "103.00"
    assert body["status"] == "PENDING"

    # It was really saved.
    saved = client.get(f"/transfers/{body['id']}")
    assert saved.status_code == 200
    assert saved.json() == body


def test_create_transfer_applies_minimum_fee(client):
    response = client.post("/transfers", json={"customerId": 1, "recipientId": 1, "amount": "10.00"})
    assert response.status_code == 201
    assert response.json()["fee"] == "2.00"
    assert response.json()["total"] == "12.00"


@pytest.mark.parametrize("amount", [10, "10.00", 1000, "1000.00"])
def test_create_transfer_accepts_boundaries(client, amount):
    response = client.post("/transfers", json={"customerId": 1, "recipientId": 1, "amount": amount})
    assert response.status_code == 201


@pytest.mark.parametrize(
    "payload, expected_text",
    [
        ({"customerId": 1, "recipientId": 1, "amount": "9.99"}, "between 10.00 and 1000.00"),
        ({"customerId": 1, "recipientId": 1, "amount": "1000.01"}, "between 10.00 and 1000.00"),
        ({"customerId": 1, "recipientId": 1, "amount": -50}, "between 10.00 and 1000.00"),
        ({"customerId": 1, "recipientId": 1, "amount": "10.005"}, "2 decimal places"),
        ({"customerId": 1, "recipientId": 1, "amount": "abc"}, "amount"),
        ({"customerId": 1, "recipientId": 1}, "amount"),
        ({"customerId": "1", "recipientId": 1, "amount": 50}, "customerId"),
        ({"customerId": 0, "recipientId": 1, "amount": 50}, "customerId"),
        ({"customerId": 1, "recipientId": 1.5, "amount": 50}, "recipientId"),
    ],
)
def test_create_transfer_rejects_invalid_input(client, payload, expected_text):
    response = client.post("/transfers", json=payload)
    assert response.status_code == 400
    assert expected_text in response.json()["detail"]


def test_create_transfer_rejects_unknown_customer(client):
    response = client.post("/transfers", json={"customerId": 999, "recipientId": 1, "amount": 50})
    assert response.status_code == 400
    assert "Customer 999 does not exist" in response.json()["detail"]


def test_create_transfer_rejects_someone_elses_recipient(client):
    # Recipient 3 belongs to customer 2, not customer 1.
    response = client.post("/transfers", json={"customerId": 1, "recipientId": 3, "amount": 50})
    assert response.status_code == 400
    assert "not a saved recipient of customer 1" in response.json()["detail"]


def test_invalid_transfer_is_not_saved(client, db):
    before = db.execute("SELECT count(*) FROM transfers").fetchone()[0]
    client.post("/transfers", json={"customerId": 1, "recipientId": 3, "amount": 50})
    after = db.execute("SELECT count(*) FROM transfers").fetchone()[0]
    assert after == before


# ------------------------------------------------------------------ GET /transfers/{id}

def test_get_transfer(client):
    response = client.get("/transfers/1")
    assert response.status_code == 200
    assert response.json()["status"] == "PAID"


def test_get_transfer_not_found(client):
    response = client.get("/transfers/99999")
    assert response.status_code == 404


def test_get_transfer_bad_id(client):
    assert client.get("/transfers/abc").status_code == 400


# ------------------------------------------------------------------ PATCH /transfers/{id}/cancel

def test_cancel_pending_transfer(client):
    response = client.patch("/transfers/3/cancel")
    assert response.status_code == 200
    assert response.json()["status"] == "CANCELLED"
    assert client.get("/transfers/3").json()["status"] == "CANCELLED"


@pytest.mark.parametrize("transfer_id, status", [(1, "PAID"), (4, "FAILED"), (7, "CANCELLED")])
def test_cancel_non_pending_transfer_conflicts(client, transfer_id, status):
    response = client.patch(f"/transfers/{transfer_id}/cancel")
    assert response.status_code == 409
    assert status in response.json()["detail"]


def test_cancel_twice_second_is_conflict(client):
    assert client.patch("/transfers/3/cancel").status_code == 200
    assert client.patch("/transfers/3/cancel").status_code == 409


def test_cancel_missing_transfer(client):
    assert client.patch("/transfers/99999/cancel").status_code == 404


# ------------------------------------------------------------------ GET /customers/{id}/transfers

def test_list_customer_transfers_newest_first(client):
    response = client.get("/customers/1/transfers")
    assert response.status_code == 200
    transfers = response.json()
    assert len(transfers) == 5
    assert all(t["customerId"] == 1 for t in transfers)
    created = [t["createdAt"] for t in transfers]
    assert created == sorted(created, reverse=True)


def test_list_customer_transfers_status_filter(client):
    response = client.get("/customers/1/transfers?status=PAID")
    assert response.status_code == 200
    statuses = {t["status"] for t in response.json()}
    assert statuses == {"PAID"}
    assert len(response.json()) == 3


def test_list_status_filter_is_case_insensitive(client):
    assert len(client.get("/customers/1/transfers?status=pending").json()) == 1


def test_list_rejects_unknown_status(client):
    response = client.get("/customers/1/transfers?status=DONE")
    assert response.status_code == 400
    assert "Invalid status" in response.json()["detail"]


def test_list_customer_with_no_transfers(client):
    response = client.get("/customers/4/transfers")
    assert response.status_code == 200
    assert response.json() == []


def test_list_unknown_customer(client):
    assert client.get("/customers/999/transfers").status_code == 404


def test_new_transfer_appears_first_in_list(client):
    created = client.post("/transfers", json={"customerId": 2, "recipientId": 3, "amount": 20}).json()
    assert client.get("/customers/2/transfers").json()[0]["id"] == created["id"]


# ------------------------------------------------------------------ database constraints

def test_database_rejects_recipient_of_another_customer(db):
    """Even if the API check were skipped, the composite foreign key blocks it."""
    import psycopg

    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        db.execute(
            "INSERT INTO transfers (customer_id, recipient_id, amount, fee, total) VALUES (1, 3, 50, 2, 52)"
        )
    db.rollback()


def test_database_rejects_unknown_status(db):
    import psycopg

    with pytest.raises(psycopg.errors.CheckViolation):
        db.execute(
            "INSERT INTO transfers (customer_id, recipient_id, amount, fee, total, status) "
            "VALUES (1, 1, 50, 2, 52, 'REFUNDED')"
        )
    db.rollback()
