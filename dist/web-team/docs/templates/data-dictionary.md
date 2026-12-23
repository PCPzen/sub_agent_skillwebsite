# Data Dictionary

> Logical-to-physical specification of every table and column. Must match `docs/contracts/db.*` and `docs/diagrams/erd.mmd` 1:1.

## Table: `<table_name>`
- **Role:** Master Data | Transaction Data | Associative (Junction) Table | Lookup
- **Primary Key Strategy:** UUIDv7 | Surrogate Identity | Composite `(col_a, col_b)`

| Field Name | Data Type | Size / Format | Key / Constraints | Description |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` / `BIGINT` | `UUIDv7` / `IDENTITY` | `PK, NOT NULL` | Unique row identifier |
| `created_at` | `TIMESTAMPTZ` | ISO-8601 UTC | `NOT NULL, DEFAULT NOW()` | Creation timestamp |
| `updated_at` | `TIMESTAMPTZ` | ISO-8601 UTC | `NOT NULL, DEFAULT NOW()` | Last update timestamp |
| `deleted_at` | `TIMESTAMPTZ` | ISO-8601 UTC | `NULL` | Soft-delete timestamp (never boolean `is_deleted`) |

## Database Designer Verification Checklist
- [ ] **Entity Integrity:** Every table has an explicit `PK` (`UNIQUE` + `NOT NULL`).
- [ ] **Referential Integrity:** Every relationship is enforced by a DB-level `FOREIGN KEY` referencing a parent `PK`.
- [ ] **M:N Resolution:** Zero direct `M:N` relationships remain; all resolved via Associative/Junction tables.
- [ ] **Resilient Schema:** `TIMESTAMPTZ` for all timestamps, `deleted_at` for soft deletes, `UUIDv7` or surrogate PKs (no random UUIDv4 clustered PKs).
- [ ] **Data Type Discipline:** Monetary values use `DECIMAL(p,s)`/`NUMERIC` (never `FLOAT`/`DOUBLE`); non-arithmetic numeric strings (phone, postal code) use `VARCHAR`/`TEXT` (never `INT`).
- [ ] **Naming:** English `snake_case`, no spaces, consistent with `docs/01-requirements/glossary.md`.
