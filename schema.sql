-- Wiremit transfers service: database schema (PostgreSQL 16)
--
-- Design notes:
--   * Money is stored as NUMERIC(12,2), never FLOAT, so cents are exact.
--   * Business rules live in the database as CHECK constraints too, so bad
--     data is rejected even if it does not come through the API.
--   * A transfer's recipient must belong to the same customer. This is
--     enforced with a composite foreign key (recipient_id, customer_id).

DROP TABLE IF EXISTS transfers;
DROP TABLE IF EXISTS recipients;
DROP TABLE IF EXISTS customers;

CREATE TABLE customers (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name   VARCHAR(120) NOT NULL CHECK (length(trim(full_name)) > 0),
    email       VARCHAR(254) NOT NULL UNIQUE,
    phone       VARCHAR(20),
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE TABLE recipients (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id  BIGINT       NOT NULL REFERENCES customers (id) ON DELETE RESTRICT,
    full_name    VARCHAR(120) NOT NULL CHECK (length(trim(full_name)) > 0),
    phone        VARCHAR(20)  NOT NULL,
    country      CHAR(2)      NOT NULL DEFAULT 'ZW',   -- ISO 3166-1 alpha-2
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
    -- Needed so transfers can reference (recipient, customer) as a pair.
    CONSTRAINT recipients_id_customer_uq UNIQUE (id, customer_id)
);

CREATE INDEX recipients_customer_idx ON recipients (customer_id);

CREATE TABLE transfers (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id   BIGINT        NOT NULL REFERENCES customers (id) ON DELETE RESTRICT,
    recipient_id  BIGINT        NOT NULL,
    amount        NUMERIC(12,2) NOT NULL CHECK (amount BETWEEN 10.00 AND 1000.00),
    fee           NUMERIC(12,2) NOT NULL CHECK (fee >= 2.00),
    total         NUMERIC(12,2) NOT NULL,
    currency      CHAR(3)       NOT NULL DEFAULT 'USD' CHECK (currency = 'USD'),
    status        VARCHAR(10)   NOT NULL DEFAULT 'PENDING'
                  CHECK (status IN ('PENDING', 'PAID', 'FAILED', 'CANCELLED')),
    created_at    TIMESTAMPTZ   NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ   NOT NULL DEFAULT now(),
    CONSTRAINT transfers_total_ck CHECK (total = amount + fee),
    -- The recipient must be one of THIS customer's saved recipients.
    CONSTRAINT transfers_recipient_belongs_fk
        FOREIGN KEY (recipient_id, customer_id)
        REFERENCES recipients (id, customer_id) ON DELETE RESTRICT
);

-- Supports GET /customers/{id}/transfers (newest first) and query (b).
CREATE INDEX transfers_customer_created_idx ON transfers (customer_id, created_at DESC);

-- Partial index: only PENDING rows, for query (a) "stuck" transfers.
CREATE INDEX transfers_pending_created_idx ON transfers (created_at) WHERE status = 'PENDING';
