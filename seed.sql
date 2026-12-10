-- Sample data for local development and tests. Not real customers.
--
-- Dates are relative to now() so the queries in queries.sql always have
-- something to show, whenever the database is created:
--   * "this month" rows use offsets of a few hours
--   * "last month" rows are placed before the 1st of the current month
--   * two PENDING transfers are older than 1 hour, one is only 20 minutes old
-- Fees follow the rule: 3% of amount, minimum USD 2.00.

INSERT INTO customers (full_name, email, phone) VALUES
    ('Tendai Moyo',     'tendai.moyo@example.com',     '+263771000001'),  -- id 1
    ('Rudo Chikwanha',  'rudo.chikwanha@example.com',  '+263772000002'),  -- id 2
    ('Farai Ncube',     'farai.ncube@example.com',     '+263773000003'),  -- id 3
    ('Nyasha Dube',     'nyasha.dube@example.com',     '+263774000004');  -- id 4: never sends

INSERT INTO recipients (customer_id, full_name, phone, country) VALUES
    (1, 'Chipo Moyo',      '+263781000011', 'ZW'),  -- id 1, belongs to Tendai
    (1, 'Blessing Sibanda','+263781000012', 'ZW'),  -- id 2, belongs to Tendai
    (2, 'Tapiwa Chikwanha','+27821000013',  'ZA'),  -- id 3, belongs to Rudo
    (3, 'Kudzai Ncube',    '+263781000014', 'ZW'),  -- id 4, belongs to Farai
    (3, 'Thabo Mokoena',   '+27821000015',  'ZA');  -- id 5, belongs to Farai

INSERT INTO transfers (customer_id, recipient_id, amount, fee, total, status, created_at) VALUES
    -- this month
    (1, 1,  100.00,  3.00,  103.00, 'PAID',      now() - interval '5 hours'),
    (1, 2,  250.00,  7.50,  257.50, 'PAID',      now() - interval '4 hours'),
    (1, 1,   50.00,  2.00,   52.00, 'PENDING',   now() - interval '3 hours'),    -- stuck
    (1, 2, 1000.00, 30.00, 1030.00, 'FAILED',    now() - interval '6 hours'),
    (2, 3,   66.67,  2.00,   68.67, 'PENDING',   now() - interval '2 hours'),    -- stuck
    (2, 3,  500.00, 15.00,  515.00, 'PAID',      now() - interval '9 hours'),
    (2, 3,   10.00,  2.00,   12.00, 'CANCELLED', now() - interval '7 hours'),
    (3, 4,   75.00,  2.25,   77.25, 'PENDING',   now() - interval '20 minutes'), -- recent, not stuck
    (3, 5,  400.00, 12.00,  412.00, 'PAID',      now() - interval '8 hours'),
    -- last month
    (2, 3,  300.00,  9.00,  309.00, 'PAID',      date_trunc('month', now()) - interval '3 days'),
    (3, 4,  120.00,  3.60,  123.60, 'PAID',      date_trunc('month', now()) - interval '5 days'),
    (1, 1,  200.00,  6.00,  206.00, 'PAID',      date_trunc('month', now()) - interval '10 days');

UPDATE transfers SET updated_at = created_at;
