# Normalization Proof (`UNF -> 1NF -> 2NF -> 3NF -> BCNF`)

> Rule: *"The key, the whole key, and nothing but the key."* Every schema must be designed to **3NF (and checked for BCNF)** before any performance-driven denormalization is considered.

## 1. Raw Entities & Anomalies Identified (UNF)
- **Insert Anomalies avoided:** ...
- **Update Anomalies avoided:** ...
- **Delete Anomalies avoided:** ...

## 2. Step-by-Step Normalization

### 1NF — Atomic Values & Primary Keys
- Repeating groups flattened (one cell = one atomic value, homogeneous column types):
  - `<table_or_form>`: ...

### 2NF — Zero Partial Dependencies (Composite Keys)
- Composite-key tables analyzed:
  - `(<pk_a>, <pk_b>) -> <full_dep_cols>`
  - Partial dependencies extracted: `<pk_a> -> ...` moved to `<parent_table>`

### 3NF — Zero Transitive Dependencies (`PK -> Non-Key A -> Non-Key B`)
- Transitive dependencies extracted:
  - `<table_name>`: `<non_key_a> -> <non_key_b>` extracted into `<new_table>`
- **Cascading Hierarchy Check:** Child tables reference ONLY their immediate parent FK (no redundant ancestor FKs).
- **Master vs Transaction Check:** Historical transaction values (e.g., `unit_price` at order time) are snapshotted in transaction tables rather than referencing mutable master prices.

### BCNF Check — Every Determinant Is a Candidate Key
- Non-trivial functional dependencies `X -> Y` verified:
  - Any determinant `X` that is not a candidate key? `None` / `<resolved_by_split>`

### Repeat-Event Key Check
- For junction/event tables where the same pair `(A, B)` can recur (e.g., borrowing, enrollment), verify PK includes event timestamp/semester or uses a surrogate PK.

## 3. Approved Denormalization (Only When Measured)
| Table / Column | Reason | Benchmark Evidence (`EXPLAIN` / latency) | Consistency Mechanism | ADR Ref |
| :--- | :--- | :--- | :--- | :--- |
| *(none — strictly 3NF/BCNF)* | | | | |
