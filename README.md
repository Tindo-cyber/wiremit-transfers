# Wiremit Transfers Service (v1)

The first version of a transfers service. Customers send USD to their saved recipients. The fee is 3% of the amount with a minimum of USD 2.00, and the customer pays amount + fee. Amounts must be between USD 10 and USD 1,000.

**Stack:** Python 3.12 · FastAPI · PostgreSQL 16 · psycopg 3 (plain SQL, no ORM) · pytest · Docker Compose · GitHub Actions

---

## Where I chose to focus, and why


I focused on the data side. I'm studying Information Systems and I enjoy working with databases, so I wanted the database itself to protect the money data, not just the API. The part I'm proudest of is that a transfer can't use another customer's recipient, because the database blocks it, not only the code:

- **Rules are enforced in the database as well as the API.** `CHECK` constraints cover the amount range, the allowed statuses, `fee >= 2.00` and `total = amount + fee`. If someone inserts a row by hand or a future service skips validation, PostgreSQL still rejects it.
- **"The recipient belongs to that customer" is a foreign key, not just an API check.** `transfers (recipient_id, customer_id)` references `recipients (id, customer_id)`, so a transfer to another customer's recipient cannot exist. There is a test for this.
- **Money is exact.** `NUMERIC(12,2)` in the database, `Decimal` in Python, and amounts returned as strings (`"103.00"`) in JSON, so no cents are lost to floating-point rounding.
- **Indexes fit the queries:** `(customer_id, created_at DESC)` for a customer's transfer history and the monthly report, and a *partial* index on `created_at WHERE status = 'PENDING'` for finding stuck transfers.
- **"This month" means Harare time**, not UTC (see assumptions).

I used plain SQL rather than an ORM so every query the API runs is visible and easy to explain.

---

## How I built this

I want to be honest about my process. I built this project with heavy help
from AI (Claude). I'm stronger in databases and business analysis than in
hand-writing code, and the brief allowed AI tools, so I used AI to help me
write the code faster.

I didn't just copy and paste it. I went through the project part by part
to understand it before committing each piece: the schema and constraints,
the SQL queries, the fee bug fixes, the API endpoints and the tests.
I've studied each part so that I can explain it.

I'm still a beginner at writing code from scratch, and I'm keen to learn.
A graduate trainee programme, working with experienced engineers on a real
system, is exactly the environment where I can grow that skill.

## Quick start (Docker)

Requirements: Docker Desktop (or Docker Engine with Compose v2).

```bash
cp .env.example .env              # then edit DB_PASSWORD in .env
docker compose up --build         # starts PostgreSQL + the API, loads schema and sample data
```

- API: http://localhost:8000
- Interactive API docs (Swagger): http://localhost:8000/docs

The schema and sample data load **only when the database volume is first created**. To reset to fresh sample data:

```bash
docker compose down -v && docker compose up --build
```

If port 5432 or 8000 is already in use on your machine, change `DB_PORT_ON_HOST` or `API_PORT` in `.env`.

## Running the tests

The tests need a PostgreSQL to talk to. The easiest way is to use the one from Docker Compose:

```bash
docker compose up -d db
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt

# use the same password as in your .env
DB_PASSWORD=change-me-locally pytest -v
# Windows PowerShell:  $env:DB_PASSWORD="change-me-locally"; pytest -v
```

The tests use a **separate database, `wiremit_test`**, which is created automatically and reset from `schema.sql` + `seed.sql` before every test. Your development data in `wiremit` is never touched.

What is tested (49 tests):
- `tests/test_fees.py`: the five cases from the brief, plus the minimum-fee boundary and half-up rounding.
- `tests/test_api.py`: every endpoint, including invalid input (amount out of range, too many decimals, wrong types, missing fields, unknown customer, someone else's recipient), 404s, 409 on cancelling non-PENDING transfers, the status filter, newest-first ordering, the health check when the database is down, and the database constraints directly.

CI (`.github/workflows/ci.yml`) runs on every push: job 1 runs the full test suite against a PostgreSQL service container; job 2 builds and starts the real `docker compose` stack, checks `/health`, and runs `queries.sql`.

---

## API

| Method | Path | Success | Errors |
|---|---|---|---|
| GET | `/health` | 200 `{"status":"ok"}` | 503 if the database can't be reached |
| POST | `/transfers` | 201 with the new transfer | 400 invalid input / unknown customer / recipient not theirs |
| GET | `/transfers/{id}` | 200 | 404 not found, 400 non-numeric id |
| PATCH | `/transfers/{id}/cancel` | 200 with the cancelled transfer | 409 if not PENDING, 404 not found |
| GET | `/customers/{id}/transfers?status=` | 200 list, newest first | 400 invalid status, 404 unknown customer |

Example transfer:

```json
{
  "id": 13, "customerId": 1, "recipientId": 2,
  "amount": "100.00", "fee": "3.00", "total": "103.00", "currency": "USD",
  "status": "PENDING",
  "createdAt": "2026-12-09T07:13:17.976+02:00", "updatedAt": "2026-12-09T07:13:17.976+02:00"
}
```

Errors always have a `detail` message; validation errors also list each field:

```json
{ "detail": "Invalid request. amount: must be between 10.00 and 1000.00 USD",
  "errors": [{ "field": "amount", "message": "must be between 10.00 and 1000.00 USD" }] }
```

### Demo script

```bash
# health
curl localhost:8000/health

# create a transfer (customer 1 -> their recipient 2)
curl -X POST localhost:8000/transfers -H "Content-Type: application/json" \
     -d '{"customerId": 1, "recipientId": 2, "amount": 100}'

# invalid: amount too small
curl -X POST localhost:8000/transfers -H "Content-Type: application/json" \
     -d '{"customerId": 1, "recipientId": 2, "amount": 5}'

# invalid: recipient 3 belongs to customer 2, not customer 1
curl -X POST localhost:8000/transfers -H "Content-Type: application/json" \
     -d '{"customerId": 1, "recipientId": 3, "amount": 50}'

# cancel a PENDING transfer (200), then try again (409)
curl -X PATCH localhost:8000/transfers/3/cancel
curl -X PATCH localhost:8000/transfers/3/cancel

# a customer's transfers, newest first, and filtered
curl localhost:8000/customers/1/transfers
curl "localhost:8000/customers/1/transfers?status=PAID"

# the three reporting queries
docker compose exec db psql -U wiremit -d wiremit -f /queries.sql
```

You can also do all of this from http://localhost:8000/docs.

---

## Database

Files: `schema.sql` (tables, constraints, indexes), `seed.sql` (sample data), `queries.sql` (reports).

- `customers` has 4 sample rows (customer 4 has never sent a transfer, for query c)
- `recipients` has 5 rows, each belonging to one customer
- `transfers` has 12 rows across all four statuses, this month and last month

Sample dates are **relative to `now()`**, so the queries always return something no matter when the database is created: two PENDING transfers are 2–3 hours old (they show up in query a), one is 20 minutes old (it doesn't).

Reporting queries in `queries.sql`:
- **(a)** PENDING transfers older than 1 hour, with customer and recipient names, oldest first.
- **(b)** Total amount and fees per customer for this month, highest first.
- **(c)** Customers who have never sent a transfer (`NOT EXISTS`).

---

## Assumptions

1. **Query (b) counts only PAID transfers.** FAILED and CANCELLED transfers moved no money and earned no fee; PENDING ones may still fail. Ranking is by total amount.
2. **"This month" is the calendar month in Harare time (`Africa/Harare`, UTC+2)**, since that is where the business runs. Timestamps are stored as `TIMESTAMPTZ`.
3. **An unknown customer on `POST /transfers` returns 400**, as the brief describes it as invalid input. On `GET /customers/{id}/transfers`, an unknown customer returns 404 because the customer is the resource in the URL.
4. **Amounts must have at most 2 decimal places.** `10.005` is rejected rather than silently rounded, because guessing with money is worse than asking the client to fix it.
5. **IDs must be JSON numbers.** `"1"` (a string) is rejected, to catch client bugs early.
6. The fee is rounded to the cent, **half up** (3.705 → 3.71), not with Python's default banker's rounding.
7. The `?status=` filter is case-insensitive (`pending` works).
8. There is no authentication in v1, because the brief doesn't ask for it (see next steps).
9. Sample seed data uses fake names and `example.com` emails, never real customer data.

## What I didn't do

- **Web/mobile frontend.** I spent the time on the data layer and tests instead. The Swagger page at `/docs` can be used to try the API.

## What I would do next

1. **Idempotency keys on `POST /transfers`.** If a phone loses signal and retries, the customer must not be charged twice. The client would send an `Idempotency-Key` header and the server would store it with a unique constraint.
2. **Authentication.** Customers should only see and cancel their own transfers. Right now anyone who knows an ID can.
3. **An audit/status-history table** (`transfer_events`) so every status change is recorded with who changed it and when, which matters for disputes and reconciliation.
4. **A connection pool** (`psycopg_pool`) instead of one connection per request, and structured logging.
5. **Schema migrations** (e.g. Alembic or Flyway) instead of `schema.sql`, so the schema can change safely after launch.
6. **Pagination** on the customer transfers list.
7. A small web page for creating and viewing transfers.

## Project layout

```
app/
  main.py        # API endpoints and validation
  fees.py        # fee calculation (Task 2 fix)
  db.py          # database connection from environment variables
tests/
  conftest.py    # test database setup and reset
  test_fees.py   # fee unit tests
  test_api.py    # endpoint tests
schema.sql  seed.sql  queries.sql
Dockerfile  docker-compose.yml  .env.example
.github/workflows/ci.yml
```
