# Pure Backend

FastAPI backend with async SQLAlchemy, PostgreSQL 14, Alembic migrations, JWT auth/RBAC, POS flows, project lifecycle, notification center, and security/audit features.

## Quick Start

Copy `.env.example` to `.env` and fill in your values.

```bash
cp .env.example .env
docker compose up
```

- Service URL: `http://localhost:8000`
- API docs: `http://localhost:8000/docs`

## Admin Account

Admin account is seeded during first migration. See `.env.example` for configuration.

## Tech Stack

- FastAPI
- SQLAlchemy 2.x (async)
- PostgreSQL 14
- Alembic
- Pydantic v2

## API Endpoint Groups

- Health: `/health`
- Authentication: `/api/auth/*`
- Products: `/api/products/*`
- Cart: `/api/cart/*`
- Promotions: `/api/promotions/*`
- Orders: `/api/orders/*`
- Payments: `/api/orders/{id}/payments`
- After-Sales: `/api/after-sales/*`
- Projects: `/api/projects/*`
- Notifications: `/api/notifications/*`
- Audit Logs: `GET /api/audit-logs`, `GET /api/audit-logs/{id}`
- Features: `CRUD /api/features`, `GET /api/features/{id}/values`, `GET /api/features/{id}/verify`
- Analytics: `GET /api/analytics/daily`, `GET /api/analytics/export`
- Operation Config: `GET/PUT /api/config`, `POST /api/config/{key}/rollback`

## Security and Audit

- Field-level encryption (Fernet/AES-256) for `users.phone_number`, `users.id_number`
- Access logs for encrypted field reads in `access_logs`
- Audit trail in `audit_logs` for key business events

## Running Tests

Run both unit and API tests:

```bash
./run_tests.sh
```

Manual test commands:

```bash
pytest unit_tests
pytest API_tests
```

`run_tests.sh` exits with:
- `0` when all tests pass
- `1` when any test fails
