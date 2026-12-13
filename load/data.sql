-- Synthetic data of the load tests. The SAME script makes a few rows or millions (psql variables
-- :quotations, :customers and :audit), so both sizes can be compared. It only runs in the
-- disposable database of docker-compose.load.yml (prepare.py checks it). Every id comes from
-- md5(), so the rows can refer to each other without slow joins.
--
-- Three years of history: 60 % of the quotations approved and the rest rejected, except the newest
-- 40 (pending review). 9 of 10 approved ones have a work order, almost all already reconciled.
\set ON_ERROR_STOP on
\timing on
SET synchronous_commit = off;

-- Filling the text indexes row by row is very slow: they are created again, identical, at the end.
CREATE TEMP TABLE text_indexes AS
SELECT indexname, indexdef FROM pg_indexes WHERE schemaname = 'public' AND indexdef LIKE '%USING gin%';
SELECT format('DROP INDEX %I', indexname) FROM text_indexes \gexec

-- NIT with its DIAN check digit: the API refuses the others.
CREATE FUNCTION pg_temp.nit(base bigint) RETURNS text LANGUAGE sql IMMUTABLE AS $$
    SELECT base || '-' || CASE WHEN r < 2 THEN r ELSE 11 - r END
    FROM (
        SELECT sum((substr(reverse(base::text), p, 1))::int
                   * (ARRAY[3, 7, 13, 17, 19, 23, 29, 37, 41])[p]) % 11 AS r
        FROM generate_series(1, 9) p
    ) x
$$;

-- 60 products. The last 10 have no history, so their price needs the (simulated) AI.
INSERT INTO product (id, code, name, unit_of_measure, status, created_at, updated_at)
SELECT md5('p' || i)::uuid, 'CARGA-' || lpad(i::text, 3, '0'),
       (ARRAY['Silla', 'Mesa', 'Tablero', 'Locker', 'Biblioteca'])[i % 5 + 1] || ' de prueba ' || i,
       'Unidad', 'ACTIVE', now() - interval '4 years', now()
FROM generate_series(1, 60) i;

INSERT INTO customer (id, customer_type, tax_id, name, address, primary_phone, email,
                      commercial_contact, status, created_at, updated_at)
SELECT md5('c' || i)::uuid, 'LEGAL_ENTITY', pg_temp.nit(800000000 + i), 'Colegio de prueba ' || i,
       'Calle ' || i % 200 || ' # 1-2', '6010000000', 'compras' || i || '@example.com',
       'Contacto ' || i % 500, 'ACTIVE', now() - interval '4 years', now()
FROM generate_series(1, :customers) i;

-- Every value below depends on i, so the tables that use it always agree. "h" mixes i (as if it
-- were random, but the same in every run): with plain remainders of i, some customers never had
-- work orders and some products were never approved, which makes the queries too easy.
CREATE TEMP VIEW source AS
SELECT i,
       now() - ((:quotations - i) * (interval '1095 days' / :quotations)) - interval '1 hour' AS issued,
       h % :customers + 1 AS customer,
       CASE WHEN i > :quotations - 40 THEN 'PENDING_REVIEW'
            WHEN h % 1009 < 605 THEN 'APPROVED' ELSE 'REJECTED' END AS status,
       h % 10007 % 10 = 1 AS without_order,
       h % 10009 % 20 = 0 AS without_customer,
       100000 + (h % 101) * 1000 AS price,
       10 + h % 89 AS quantity
FROM (SELECT i, ('x' || substr(md5(i::text), 1, 7))::bit(28)::int AS h
      FROM generate_series(1, :quotations) i) n;

INSERT INTO quotation (id, quotation_number, customer_id, issued_at, requester_full_name,
                       requester_email, requester_phone, requester_institution, requester_tax_id,
                       currency, commercial_terms, valid_until, estimated_dispatch_date,
                       dispatch_date_source, status, rejection_reason, access_key, created_at,
                       updated_at, approved_at, rejected_at, approved_by_name,
                       estimated_total_min, estimated_total_max, final_total,
                       has_active_work_order)
SELECT md5('q' || i)::uuid,
       'COT-' || to_char(issued AT TIME ZONE 'America/Bogota', 'YYYYMMDD') || '-'
           || CASE WHEN i < 100000 THEN lpad(i::text, 5, '0') ELSE i::text END,
       CASE WHEN status = 'APPROVED' AND NOT without_customer THEN md5('c' || customer)::uuid END,
       issued, 'Solicitante ' || i % 5000, 'solicitante' || i % 5000 || '@example.com',
       '3000000000', 'Colegio de prueba ' || customer, '', 'COP', '', (issued + interval '15 days')::date,
       CASE WHEN status = 'APPROVED' THEN (issued + interval '20 days')::date END,
       CASE WHEN status = 'APPROVED' THEN 'MANUAL' ELSE '' END,
       status, CASE WHEN status = 'REJECTED' THEN 'Motivo de prueba' ELSE '' END,
       md5('k' || i), issued, issued,
       CASE WHEN status = 'APPROVED' THEN issued + interval '30 minutes' END,
       CASE WHEN status = 'REJECTED' THEN issued + interval '30 minutes' END,
       CASE WHEN status = 'APPROVED' THEN 'Administradora de prueba' ELSE '' END,
       price * quantity * 2, price * quantity * 2,
       CASE WHEN status = 'APPROVED' THEN price * quantity * 2 END,
       status = 'APPROVED' AND NOT without_order AND NOT without_customer
FROM source;

-- Two items per quotation.
INSERT INTO quotation_item (id, quotation_id, position, product_id, product_code, description,
                            unit_of_measure, quantity, unit_price_min, unit_price_max,
                            final_unit_price, price_source)
SELECT md5('qi' || i || '-' || n)::uuid, md5('q' || i)::uuid, n, md5('p' || p)::uuid,
       'CARGA-' || lpad(p::text, 3, '0'),
       (ARRAY['Silla', 'Mesa', 'Tablero', 'Locker', 'Biblioteca'])[p % 5 + 1] || ' de prueba ' || p,
       'Unidad', quantity, price, price, CASE WHEN status = 'APPROVED' THEN price END, 'HISTORY'
FROM (SELECT s.*, n, (i + n * 7) % 50 + 1 AS p FROM source s, generate_series(0, 1) n) x;

-- Work orders: the newest 20 pending (in the export queue), 40 exported, the rest reconciled.
CREATE TEMP TABLE orders AS
SELECT s.*, row_number() OVER (ORDER BY i) AS n,
       row_number() OVER (ORDER BY i DESC) AS newest
FROM source s WHERE status = 'APPROVED' AND NOT without_order AND NOT without_customer;

INSERT INTO work_order (id, order_number, quotation_id, quotation_number, customer_id,
                        customer_tax_id, customer_name, agreed_delivery_date, actual_dispatch_date,
                        status, cancellation_reason, created_at, created_by_name, updated_at,
                        quotation_approved_at, registered_at)
SELECT md5('w' || o.i)::uuid,
       'OT-' || to_char(issued AT TIME ZONE 'America/Bogota', 'YYYYMMDD') || '-'
           || CASE WHEN n < 100000 THEN lpad(n::text, 5, '0') ELSE n::text END,
       md5('q' || i)::uuid,
       'COT-' || to_char(issued AT TIME ZONE 'America/Bogota', 'YYYYMMDD') || '-'
           || CASE WHEN i < 100000 THEN lpad(i::text, 5, '0') ELSE i::text END,
       md5('c' || customer)::uuid, pg_temp.nit(800000000 + customer),
       'Colegio de prueba ' || customer, (issued + interval '20 days')::date,
       CASE WHEN newest > 60 THEN least((issued + (5 + i % 15) * interval '1 day')::date, current_date) END,
       CASE WHEN newest <= 20 THEN 'PENDING'
            WHEN newest <= 60 THEN 'REGISTERED_IN_ACCOUNTING' ELSE 'RECONCILED' END,
       '', issued + interval '40 minutes', 'Operario de prueba', issued, issued + interval '30 minutes',
       CASE WHEN newest > 20 THEN issued + interval '50 minutes' END
FROM orders o;

INSERT INTO work_order_item (id, work_order_id, position, product_id, product_code, description,
                             unit_of_measure, quantity)
SELECT md5('wi' || i || '-' || n2)::uuid, md5('w' || i)::uuid, n2, md5('p' || p)::uuid,
       'CARGA-' || lpad(p::text, 3, '0'),
       (ARRAY['Silla', 'Mesa', 'Tablero', 'Locker', 'Biblioteca'])[p % 5 + 1] || ' de prueba ' || p,
       'Unidad', quantity
FROM (SELECT o.*, n2, (i + n2 * 7) % 50 + 1 AS p FROM orders o, generate_series(0, 1) n2) x;

INSERT INTO processing_queue_entry (id, work_order_id, status, enqueued_at, exported_at)
SELECT md5('e' || i)::uuid, md5('w' || i)::uuid,
       CASE WHEN newest <= 20 THEN 'PENDING_EXPORT' ELSE 'EXPORTED' END,
       issued + interval '40 minutes', CASE WHEN newest > 20 THEN issued + interval '50 minutes' END
FROM orders;

INSERT INTO audit_entry (id, occurred_at, actor_type, actor_label, source_ip, action, entity_type,
                         entity_id, new_values, reason, result)
SELECT md5('a' || i)::uuid,
       now() - ((:audit - i) * (interval '1095 days' / :audit)) - interval '1 hour',
       'ANONYMOUS', 'virtual-assistant:solicitante' || i % 5000 || '@example.com', '10.0.0.1',
       (ARRAY['CREATED', 'UPDATED', 'APPROVED', 'STATUS_CHANGED'])[i % 4 + 1],
       (ARRAY['Quotation', 'WorkOrder', 'Customer', 'Product'])[i % 4 + 1],
       md5('q' || i % :quotations + 1)::uuid::text,
       jsonb_build_object('quotation_number', 'COT-' || i, 'status', 'PENDING_REVIEW'), '', 'SUCCESS'
FROM generate_series(1, :audit) i;

INSERT INTO quotation_counter (id, last_number) VALUES (1, :quotations)
ON CONFLICT (id) DO UPDATE SET last_number = excluded.last_number;
INSERT INTO work_order_counter (id, last_number) SELECT 1, count(*) FROM orders
ON CONFLICT (id) DO UPDATE SET last_number = excluded.last_number;

SELECT indexdef FROM text_indexes \gexec

-- What autovacuum does in the background in a real system.
VACUUM (ANALYZE);
-- Writes everything to the disk now, so it does not slow down the measurement.
CHECKPOINT;
SELECT pg_size_pretty(pg_database_size(current_database())) AS database_size,
       (SELECT count(*) FROM quotation) AS quotations,
       (SELECT count(*) FROM quotation_item) AS items,
       (SELECT count(*) FROM work_order) AS work_orders,
       (SELECT count(*) FROM audit_entry) AS audit_entries,
       (SELECT count(*) FROM customer) AS customers;
