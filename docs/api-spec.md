# API Specification

**Base URL:** `http://localhost:8000`
**API Documentation:** `http://localhost:8000/docs` (Swagger UI)

All endpoints return JSON. Error responses follow the format:
```json
{"code": <int>, "msg": "<string>", "detail": "<string>"}
```

Authentication is via `Authorization: Bearer <access_token>` header unless noted otherwise.

---

## 1. Health Check

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/health` | No | Service health status |

---

## 2. Authentication (`/api/auth`)

| Method | Path | Auth | Roles | Description |
|--------|------|------|-------|-------------|
| POST | `/api/auth/register` | No | — | Register a new user |
| POST | `/api/auth/login` | No | — | Login, returns JWT access + refresh tokens |
| POST | `/api/auth/refresh` | No | — | Refresh tokens using refresh token |
| GET | `/api/auth/me` | Yes | Any | Get current user profile |
| PUT | `/api/auth/me` | Yes | Any | Update current user profile (phone, ID number) |

### Register Request
```json
{
  "username": "string (required, unique)",
  "password": "string (required, min 8 chars)",
  "role": "string (optional, default: project_applicant)",
  "phone_number": "string (optional, encrypted)",
  "id_number": "string (optional, encrypted)"
}
```

### Login Response
```json
{
  "access_token": "string",
  "refresh_token": "string",
  "token_type": "bearer"
}
```

### Security Rules
- Account locks for 15 minutes after 5 consecutive failed login attempts (HTTP 423)
- Passwords stored with bcrypt hashing

---

## 3. Products (`/api/products`)

| Method | Path | Auth | Roles | Description |
|--------|------|------|-------|-------------|
| POST | `/api/products` | Yes | admin, store_manager | Create product |
| GET | `/api/products` | Yes | Any | List products (paginated) |
| GET | `/api/products/search?q={query}` | Yes | Any | Quick search by barcode/pinyin/internal code/name (top 20) |
| GET | `/api/products/{id}` | Yes | Any | Get single product |
| PUT | `/api/products/{id}` | Yes | admin, store_manager | Update product |
| DELETE | `/api/products/{id}` | Yes | admin | Soft delete (set status to inactive) |

### Product Fields
```json
{
  "barcode": "string (unique)",
  "pinyin_code": "string (optional)",
  "internal_code": "string (unique)",
  "name": "string",
  "price": "decimal (> 0)",
  "category": "string",
  "stock": "integer (>= 0)",
  "status": "active | inactive"
}
```

---

## 4. Shopping Cart (`/api/cart`)

| Method | Path | Auth | Roles | Description |
|--------|------|------|-------|-------------|
| POST | `/api/cart/items` | Yes | Any | Add item to cart |
| GET | `/api/cart` | Yes | Any | Get current user's cart with totals |
| PUT | `/api/cart/items/{item_id}` | Yes | Any | Update item quantity |
| DELETE | `/api/cart/items/{item_id}` | Yes | Any | Remove item from cart |
| DELETE | `/api/cart` | Yes | Any | Clear entire cart |

Stock availability validated when adding or updating items.

---

## 5. Promotions (`/api/promotions`)

| Method | Path | Auth | Roles | Description |
|--------|------|------|-------|-------------|
| POST | `/api/promotions` | Yes | admin, store_manager | Create promotion rule |
| GET | `/api/promotions` | Yes | admin, store_manager | List promotion rules (paginated) |
| GET | `/api/promotions/{id}` | Yes | admin, store_manager | Get single promotion rule |
| PUT | `/api/promotions/{id}` | Yes | admin, store_manager | Update promotion rule |
| DELETE | `/api/promotions/{id}` | Yes | admin, store_manager | Delete promotion rule |

### Promotion Types
- `spend_and_save` — Spend X amount, save Y
- `buy_and_get_free` — Buy X items, get Y free
- `tiered_pricing` — Different unit prices by quantity tier
- `purchase_limit` — Maximum quantity per order

### Promotion Rule Fields
```json
{
  "name": "string",
  "type": "spend_and_save | buy_and_get_free | tiered_pricing | purchase_limit",
  "conditions": {"key": "value (type-specific parameters)"},
  "discount_value": "decimal (>= 0)",
  "is_active": "boolean",
  "priority": "integer (lower = higher priority)",
  "start_date": "datetime (optional)",
  "end_date": "datetime (optional)"
}
```

---

## 6. Orders (`/api/orders`)

| Method | Path | Auth | Roles | Description |
|--------|------|------|-------|-------------|
| POST | `/api/orders` | Yes | Any | Create order from cart (applies promotions, deducts stock) |
| GET | `/api/orders` | Yes | Any* | List orders (paginated, filterable) |
| GET | `/api/orders/{id}` | Yes | Any* | Order detail with line items |
| POST | `/api/orders/{id}/void` | Yes | Any* | Void a pending order (restores stock) |
| GET | `/api/orders/{id}/receipt` | Yes | Any* | Get structured receipt JSON |

*Users see only their own orders. Admin and store_manager can see all orders.

### Query Parameters (List)
- `offset` (int, default 0)
- `limit` (int, default 20, max 100)
- `status` (enum: pending, settled, voided, returned)
- `start_date` (date)
- `end_date` (date)

### Business Rules
- Orders auto-void after 30 minutes if unsettled
- Stock deducted on creation, restored on void
- Active promotions applied automatically at creation

---

## 7. Payments (`/api/orders/{id}/payments`)

| Method | Path | Auth | Roles | Description |
|--------|------|------|-------|-------------|
| POST | `/api/orders/{id}/payments` | Yes | Any* | Record a payment |
| GET | `/api/orders/{id}/payments` | Yes | Any* | List payments for an order |

### Payment Request
```json
{
  "method": "cash | bank_card | stored_value",
  "amount": "decimal (> 0)",
  "reference_number": "string (optional)"
}
```

### Payment Response (List)
```json
{
  "items": [...],
  "total_paid": "decimal",
  "remaining_due": "decimal",
  "order_status": "string"
}
```

### Business Rules
- Split payment: multiple payments per order with different methods
- Order settles when `total_paid >= grand_total`
- Cannot pay for voided, settled, or returned orders
- Payment amount cannot exceed remaining balance

---

## 8. After-Sales (`/api/after-sales`)

| Method | Path | Auth | Roles | Description |
|--------|------|------|-------|-------------|
| POST | `/api/after-sales` | Yes | Any* | Create return/exchange request |
| GET | `/api/after-sales` | Yes | Any* | List after-sales orders (paginated) |
| GET | `/api/after-sales/{id}` | Yes | Any* | After-sales detail |
| POST | `/api/after-sales/{id}/approve` | Yes | admin, store_manager | Approve request |
| POST | `/api/after-sales/{id}/complete` | Yes | admin, store_manager | Complete with reverse settlement |
| POST | `/api/after-sales/{id}/reject` | Yes | admin, store_manager | Reject request |

### Create Request Headers
- `idempotency_key` (required) — Prevents duplicate refund processing

### Business Rules
- Only settled orders can have after-sales requests
- Returns allowed within 7 days of `settled_at`
- Cumulative refunds cannot exceed original order `grand_total`
- Completion restores stock and creates negative payment record
- Same `idempotency_key` returns existing record without creating duplicate

---

## 9. Projects (`/api/projects`)

| Method | Path | Auth | Roles | Description |
|--------|------|------|-------|-------------|
| POST | `/api/projects` | Yes | project_applicant | Create project |
| GET | `/api/projects` | Yes | Varies | List projects (filtered) |
| GET | `/api/projects/{id}` | Yes | Varies | Project detail with current version |
| PUT | `/api/projects/{id}` | Yes | Owner | Edit project (draft/rejected only) |
| POST | `/api/projects/{id}/submit` | Yes | Owner | Submit for review (creates new version) |
| POST | `/api/projects/{id}/review` | Yes | reviewer | Approve or reject with comment |
| POST | `/api/projects/{id}/deactivate` | Yes | admin | Deactivate project |
| POST | `/api/projects/{id}/versions/{version_id}/attachments` | Yes | Varies | Upload attachment |
| GET | `/api/projects/{id}/versions` | Yes | Varies | List all versions |

### Project Statuses
`draft` → `under_review` → `approved` / `rejected` → (resubmit) → `under_review` → ...
`deactivated` (terminal state, admin only)

### Attachment Rules
- Allowed types: PDF, JPG, PNG
- Max size: 20MB per file
- SHA-256 fingerprint computed and stored for integrity verification

---

## 10. Notifications (`/api/notifications`)

| Method | Path | Auth | Roles | Description |
|--------|------|------|-------|-------------|
| GET | `/api/notifications` | Yes | Any | List current user's notifications (paginated) |
| GET | `/api/notifications/unread-count` | Yes | Any | Count of unread notifications |
| POST | `/api/notifications/{id}/read` | Yes | Any | Mark notification as read |
| POST | `/api/notifications/read-all` | Yes | Any | Mark all notifications as read |

### Event Types
- `pending_approval` — Project submitted for review
- `review_completed` — Project review decision made
- `contract_expiration` — Contract expiring soon
- `budget_alert` — Budget threshold reached

### Frequency Control
Same event type + object combination: max 1 notification per 10 minutes per recipient.

---

## 11. Audit Logs (`/api/audit-logs`)

| Method | Path | Auth | Roles | Description |
|--------|------|------|-------|-------------|
| GET | `/api/audit-logs` | Yes | admin | List audit logs (paginated, filterable) |
| GET | `/api/audit-logs/{id}` | Yes | admin | Single audit log entry |

Read-only. No update or delete operations. Logs include: user_id, action, resource_type, resource_id, ip_address, before/after snapshots, timestamp.

---

## 12. Feature Library (`/api/features`)

| Method | Path | Auth | Roles | Description |
|--------|------|------|-------|-------------|
| POST | `/api/features` | Yes | admin | Create feature definition |
| GET | `/api/features` | Yes | admin | List feature definitions (paginated) |
| GET | `/api/features/{feature_id}` | Yes | admin | Get feature definition |
| PUT | `/api/features/{feature_id}` | Yes | admin | Update feature definition |
| DELETE | `/api/features/{feature_id}` | Yes | admin | Delete feature definition |
| GET | `/api/features/{feature_id}/values` | Yes | Any | Get feature values (hot/cold status) |
| GET | `/api/features/{feature_id}/verify` | Yes | Any | Verify consistency of stored vs recalculated value |

### Query Parameters (Values)
- `entity_type` (string)
- `entity_id` (string)

### Hot/Cold Semantics
- **Hot:** `expires_at > now` — value returned directly
- **Cold:** `expires_at <= now` — value returned with `needs_recalculation: true`

---

## 13. Operation Analytics (`/api/analytics`)

| Method | Path | Auth | Roles | Description |
|--------|------|------|-------|-------------|
| GET | `/api/analytics/daily?date=YYYY-MM-DD` | Yes | admin, store_manager | Daily metrics |
| GET | `/api/analytics/export?start_date=X&end_date=Y` | Yes | admin, store_manager | CSV export |

### Daily Metrics Response
```json
{
  "date": "2026-03-24",
  "transaction_volume": 150,
  "total_revenue": "45230.00",
  "conversion_rate": 78.5,
  "active_users": 12,
  "dispute_rate": 2.3
}
```

Metrics aggregated from actual Order, PaymentRecord, and AfterSalesOrder tables.

---

## 14. Operation Configuration (`/api/config`)

| Method | Path | Auth | Roles | Description |
|--------|------|------|-------|-------------|
| GET | `/api/config` | Yes | admin | List all configs (paginated) |
| GET | `/api/config/{key}` | Yes | admin | Get single config |
| PUT | `/api/config/{key}` | Yes | admin | Update config (saves previous value for rollback) |
| POST | `/api/config/{key}/rollback` | Yes | admin | Restore previous value |

### Update Request
```json
{
  "value": {"any": "json"},
  "rollout_percentage": 50
}
```

Rollout percentage (0-100) controls gradual feature rollout. Rollback restores both value and rollout percentage to their previous state.
