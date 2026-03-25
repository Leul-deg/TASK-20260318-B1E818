# Design Document

## 1. Architecture Overview

The system follows a **layered architecture** pattern with clear separation of concerns:

```
Routers (API Layer)
    ↓
Services (Business Logic)
    ↓
Repositories (Data Access)
    ↓
Models (Database / ORM)
```

- **Routers** handle HTTP request/response, input validation via Pydantic schemas, and RBAC enforcement via dependency injection.
- **Services** contain all business logic, validation rules, and orchestration between multiple repositories.
- **Repositories** encapsulate database queries and provide a clean data access interface.
- **Models** define SQLAlchemy ORM mappings to PostgreSQL tables.

## 2. Technology Stack

| Component | Technology | Version |
|-----------|-----------|---------|
| Framework | FastAPI | 0.115.5 |
| ORM | SQLAlchemy (async) | 2.0.36 |
| Database | PostgreSQL | 14 |
| Migrations | Alembic | 1.14.0 |
| Validation | Pydantic v2 | 2.10.2 |
| Auth | PyJWT + bcrypt | JWT tokens |
| Encryption | cryptography (Fernet) | 44.0.1 |
| Server | Uvicorn | 0.32.1 |
| Testing | pytest + httpx | pytest 8.3.4 |
| Containerization | Docker + Docker Compose | Multi-service |

## 3. Domain Model

### 3.1 Core Entities

```
User ──< Order ──< OrderLine >── Product
  │         │           │
  │         │      PromotionRule
  │         │
  │         ├──< PaymentRecord
  │         │
  │         └──< AfterSalesOrder ──< AfterSalesLine
  │
  ├──< Cart ──< CartItem >── Product
  │
  ├──< Project ──< ProjectVersion ──< Attachment
  │
  └──< Notification
```

### 3.2 Entity Descriptions

| Entity | Purpose |
|--------|---------|
| **User** | System users with role-based access (admin, store_manager, cashier, project_applicant, reviewer) |
| **Product** | Retail products with barcode, pinyin code, internal code, pricing, and stock management |
| **Cart / CartItem** | Per-user shopping cart stored in DB for POS checkout flow |
| **PromotionRule** | Configurable discount rules: spend-and-save, buy-and-get-free, tiered pricing, purchase limits |
| **Order / OrderLine** | Transaction records with line items, discounts, and promotion references |
| **PaymentRecord** | Individual payment entries supporting split payment across methods (cash, bank card, stored value) |
| **AfterSalesOrder / AfterSalesLine** | Return/exchange requests with reverse settlement, traceability to original orders |
| **Project / ProjectVersion** | Incubation project lifecycle with versioned submissions and diff tracking |
| **Attachment** | File attachments for project versions (PDF/JPG/PNG, 20MB limit, SHA-256 fingerprints) |
| **Notification / NotificationFrequencyLog** | In-site messaging system with event-driven triggers and 10-minute throttling |
| **FeatureDefinition / FeatureValue** | Feature library with sliding window, frequency, and correlation calculations; hot/cold TTL storage |
| **OperationConfig** | Key-value configuration with rollout percentage control and one-click rollback |
| **AuditLog / AccessLog** | Immutable audit trail for critical operations and encrypted field access tracking |

## 4. Authentication & Authorization

### 4.1 Authentication Flow

1. User registers with username + password (min 8 chars, bcrypt hashed)
2. Login returns JWT access token (30 min) + refresh token (7 days)
3. Access token required in `Authorization: Bearer <token>` header
4. Refresh token endpoint rotates both tokens

### 4.2 Account Security

- **Brute-force protection:** Account locks for 15 minutes after 5 consecutive failed login attempts
- **Field-level encryption:** Sensitive fields (phone_number, id_number) stored with Fernet encryption
- **Access logging:** Every decryption of encrypted fields is logged to the AccessLog table

### 4.3 Role-Based Access Control (RBAC)

| Role | Permissions |
|------|------------|
| **admin** | Full access to all resources and configuration |
| **store_manager** | Product management, order access, after-sales approval, analytics |
| **cashier** | POS operations: product search, cart, orders, payments |
| **project_applicant** | Create and manage own projects, submit for review |
| **reviewer** | Review submitted projects (approve/reject) |

## 5. Key Business Rules

### 5.1 Order Lifecycle

```
Cart → [Create Order] → Pending → [Payment] → Settled
                            │                      │
                     [30 min timeout]          [After-Sales]
                            │                      │
                          Voided              Returned (full return)
```

- Orders auto-void after 30 minutes if unsettled (background task, 60s interval)
- Stock deducted on order creation, restored on void
- Promotions applied at order creation time

### 5.2 Payment Rules

- Offline accounting only (no external payment gateway)
- Split payment: multiple payment records per order (cash + bank_card + stored_value)
- Order settles when `sum(payments) >= grand_total`
- Cannot pay for voided, settled, or returned orders

### 5.3 After-Sales Rules

- Only settled orders eligible for returns/exchanges
- 7-day return window from `settled_at` date
- Cumulative refunds across all after-sales cannot exceed original `grand_total`
- Idempotency via `idempotency_key` header prevents duplicate refund processing
- Completion restores stock and creates negative payment record

### 5.4 Promotion Engine

Four promotion types evaluated by priority:
1. **Spend-and-save:** Order subtotal meets threshold → flat discount distributed proportionally
2. **Buy-and-get-free:** Buy X units of a product, get Y units free
3. **Tiered pricing:** Different unit prices based on quantity tiers
4. **Purchase limit:** Caps quantity per order, discounts excess units

Conflict resolution: best discount per line item wins, with priority as tiebreaker.

## 6. Infrastructure

### 6.1 Docker Architecture

```
docker-compose.yml
├── db (PostgreSQL 14)
│   ├── Port: 5432 (internal)
│   ├── Volume: postgres_data
│   └── Healthcheck: pg_isready
└── app (FastAPI)
    ├── Port: 8000 (exposed)
    ├── Auto-runs Alembic migrations on startup
    └── Seeds default admin user via migration
```

### 6.2 Error Handling

All errors return standardized JSON:

```json
{
  "code": 400,
  "msg": "VALIDATION_ERROR",
  "detail": "Password must be at least 8 characters"
}
```

### 6.3 Logging

Structured JSON logging with fields: timestamp, level, logger, message, request_id, method, path, status_code, duration_ms.

### 6.4 Database Migrations

13 sequential Alembic migrations covering all tables, from initial user schema through feature library and operation config. Migrations auto-run on container startup.

## 7. Testing Strategy

- **Unit tests** (`unit_tests/`): Test pure business logic (promotions, payments, refunds, account locking, notifications, auto-void, project diffing) using mocked dependencies
- **API tests** (`API_tests/`): End-to-end tests using httpx AsyncClient against an in-memory SQLite database, covering auth flows, CRUD operations, order lifecycle, after-sales, projects, and permission checks
- **Execution:** `./run_tests.sh` runs both suites and prints a summary with pass/fail counts
