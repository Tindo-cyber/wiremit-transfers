"""Wiremit transfers API (v1)."""

from decimal import Decimal
from typing import Optional

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Path, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, StrictInt, field_validator

from app.db import connection_info, get_connection
from app.fees import calculate_fee

MIN_AMOUNT = Decimal("10.00")
MAX_AMOUNT = Decimal("1000.00")
STATUSES = {"PENDING", "PAID", "FAILED", "CANCELLED"}
MAX_ID = 2**63 - 1  # largest value a PostgreSQL BIGINT can hold

app = FastAPI(title="Wiremit Transfers API", version="1.0.0")


# ---------------------------------------------------------------- validation

class TransferCreate(BaseModel):
    """Request body for POST /transfers."""

    customerId: StrictInt   # StrictInt: "1" or true are rejected, only 1
    recipientId: StrictInt
    amount: Decimal

    @field_validator("customerId", "recipientId")
    @classmethod
    def positive_id(cls, value: int) -> int:
        if value <= 0 or value > MAX_ID:
            raise ValueError("must be a positive whole number")
        return value

    @field_validator("amount")
    @classmethod
    def valid_amount(cls, value: Decimal) -> Decimal:
        if not value.is_finite():
            raise ValueError("must be a number")
        if value.as_tuple().exponent < -2:
            raise ValueError("must have at most 2 decimal places (cents)")
        if value < MIN_AMOUNT or value > MAX_AMOUNT:
            raise ValueError(f"must be between {MIN_AMOUNT} and {MAX_AMOUNT} USD")
        return value


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    """Return 400 (not FastAPI's default 422) with a readable message per field."""
    errors = []
    for err in exc.errors():
        field = ".".join(str(part) for part in err["loc"] if part not in ("body", "path", "query"))
        message = err["msg"].removeprefix("Value error, ")
        errors.append({"field": field or "body", "message": message})
    summary = "; ".join(f"{e['field']}: {e['message']}" for e in errors)
    return JSONResponse(status_code=400, content={"detail": f"Invalid request. {summary}", "errors": errors})


# ---------------------------------------------------------------- helpers

def to_json(row: dict) -> dict:
    """Convert a transfers row to the API shape. Money is returned as a string
    like "103.00" so clients never lose cents to floating-point rounding."""
    return {
        "id": row["id"],
        "customerId": row["customer_id"],
        "recipientId": row["recipient_id"],
        "amount": f"{row['amount']:.2f}",
        "fee": f"{row['fee']:.2f}",
        "total": f"{row['total']:.2f}",
        "currency": row["currency"].strip(),
        "status": row["status"],
        "createdAt": row["created_at"].isoformat(),
        "updatedAt": row["updated_at"].isoformat(),
    }


TransferId = Path(gt=0, le=MAX_ID, description="Transfer ID")


# ---------------------------------------------------------------- endpoints

@app.get("/health")
def health():
    """Liveness + database check. 503 if PostgreSQL can't be reached."""
    try:
        with psycopg.connect(connection_info()) as conn:
            conn.execute("SELECT 1")
    except psycopg.OperationalError:
        return JSONResponse(status_code=503, content={"status": "error", "detail": "database unreachable"})
    return {"status": "ok"}


@app.post("/transfers", status_code=201)
def create_transfer(body: TransferCreate, conn=Depends(get_connection)):
    customer = conn.execute("SELECT id FROM customers WHERE id = %s", (body.customerId,)).fetchone()
    if customer is None:
        raise HTTPException(400, f"Customer {body.customerId} does not exist.")

    recipient = conn.execute(
        "SELECT id FROM recipients WHERE id = %s AND customer_id = %s",
        (body.recipientId, body.customerId),
    ).fetchone()
    if recipient is None:
        raise HTTPException(400, f"Recipient {body.recipientId} is not a saved recipient of customer {body.customerId}.")

    fee = calculate_fee(body.amount)
    total = body.amount + fee

    row = conn.execute(
        """
        INSERT INTO transfers (customer_id, recipient_id, amount, fee, total, status)
        VALUES (%s, %s, %s, %s, %s, 'PENDING')
        RETURNING *
        """,
        (body.customerId, body.recipientId, body.amount, fee, total),
    ).fetchone()
    return to_json(row)


@app.get("/transfers/{transfer_id}")
def get_transfer(transfer_id: int = TransferId, conn=Depends(get_connection)):
    row = conn.execute("SELECT * FROM transfers WHERE id = %s", (transfer_id,)).fetchone()
    if row is None:
        raise HTTPException(404, f"Transfer {transfer_id} not found.")
    return to_json(row)


@app.patch("/transfers/{transfer_id}/cancel")
def cancel_transfer(transfer_id: int = TransferId, conn=Depends(get_connection)):
    # One atomic statement: the status check and the update happen together,
    # so two cancel requests (or a cancel racing a payment) can't both win.
    row = conn.execute(
        """
        UPDATE transfers
           SET status = 'CANCELLED', updated_at = now()
         WHERE id = %s AND status = 'PENDING'
        RETURNING *
        """,
        (transfer_id,),
    ).fetchone()
    if row is not None:
        return to_json(row)

    # Nothing was updated: either the transfer doesn't exist, or it isn't PENDING.
    existing = conn.execute("SELECT status FROM transfers WHERE id = %s", (transfer_id,)).fetchone()
    if existing is None:
        raise HTTPException(404, f"Transfer {transfer_id} not found.")
    raise HTTPException(
        409, f"Transfer {transfer_id} is {existing['status']}; only PENDING transfers can be cancelled."
    )


@app.get("/customers/{customer_id}/transfers")
def list_customer_transfers(
    customer_id: int = Path(gt=0, le=MAX_ID),
    status: Optional[str] = Query(default=None, description="PENDING, PAID, FAILED or CANCELLED"),
    conn=Depends(get_connection),
):
    if status is not None:
        status = status.upper()
        if status not in STATUSES:
            raise HTTPException(400, f"Invalid status '{status}'. Use one of: {', '.join(sorted(STATUSES))}.")

    customer = conn.execute("SELECT id FROM customers WHERE id = %s", (customer_id,)).fetchone()
    if customer is None:
        raise HTTPException(404, f"Customer {customer_id} not found.")

    rows = conn.execute(
        """
        SELECT * FROM transfers
         WHERE customer_id = %s
           AND (%s::text IS NULL OR status = %s)
         ORDER BY created_at DESC, id DESC
        """,
        (customer_id, status, status),
    ).fetchall()
    return [to_json(r) for r in rows]
