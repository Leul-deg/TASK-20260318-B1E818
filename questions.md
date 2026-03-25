# Business Logic Questions

## 1. Payment Split Behavior and Overpayment
- **Question:** The prompt says "split payment support" but does not specify whether overpayment should be allowed or how partial payments interact with order state.
- **Understanding:** Each payment records an exact amount and method. The order should only transition to "settled" when the cumulative total meets or exceeds the grand total. Overpayment beyond the remaining balance should be rejected to prevent accounting discrepancies.
- **Solution:** Implemented a running total check — each new payment is validated against the remaining due amount. Order status transitions to `settled` with `settled_at` timestamp only when `sum(payments) >= grand_total`.

## 2. Purchase Limit Scope — Per Order vs Per Customer Lifetime
- **Question:** The prompt mentions "purchase limits" as a promotion rule but does not clarify whether the limit applies per-order or across the customer's historical orders.
- **Understanding:** For an offline retail POS system, per-order limits are the practical approach since cashiers process individual transactions. Cross-order tracking would require customer identification and historical lookup, which is beyond the offline checkout scope.
- **Solution:** Implemented purchase limits as per-order enforcement. When a line item exceeds `max_qty`, excess units are removed and the effective quantity is capped. Documented this as a known limitation in the codebase.

## 3. After-Sales Return Window Starting Point
- **Question:** The prompt states "returns allowed within 7 days of transaction" but does not specify whether the window starts from order creation or order settlement (payment completion).
- **Understanding:** The return window should logically start from when the customer completed payment (`settled_at`), not when the order was created, since an unsettled order has no completed transaction to return against.
- **Solution:** The 7-day window is calculated from `Order.settled_at`. Only settled orders can have after-sales requests, and the system rejects returns if `now > settled_at + 7 days`.

## 4. Cumulative Refunds Across Multiple After-Sales Requests
- **Question:** The prompt says "refund amount not exceeding the original order amount" but does not clarify whether this applies per-request or cumulatively across multiple after-sales orders for the same original order.
- **Understanding:** A customer could file multiple partial returns. The total refunded amount across all after-sales requests for the same order must not exceed the original `grand_total`.
- **Solution:** When creating a new after-sales request, the system sums all existing non-rejected refund amounts for the same `original_order_id` and validates that `existing_refunds + new_refund_amount <= grand_total`.

## 5. Promotion Conflict Resolution
- **Question:** The prompt mentions multiple promotion types but does not specify how conflicts are handled when multiple promotions apply to the same item.
- **Understanding:** Only the best (highest discount) promotion should apply per item to avoid compounding discounts. Priority ordering should serve as a tiebreaker when two promotions yield the same discount amount.
- **Solution:** The promotion engine evaluates all active rules sorted by priority. For each line item, the candidate with the largest discount wins. Ties are broken by lower priority number (higher priority), then by lower promotion ID.

## 6. Order Auto-Void and Stock Restoration
- **Question:** The prompt says orders are "automatically voided if not settled within 30 minutes" but does not detail what happens to reserved stock.
- **Understanding:** When an order is created, product stock is deducted. If the order is voided (manually or automatically), the deducted stock must be restored to maintain inventory accuracy.
- **Solution:** A background task runs every 60 seconds via FastAPI's lifespan. It queries pending orders older than 30 minutes, restores stock for each order line, and sets the order status to `voided` with `voided_at` timestamp.

## 7. Project Version Diff Granularity
- **Question:** The prompt mentions "difference summaries are retained" between project versions but does not specify the depth of comparison.
- **Understanding:** A recursive key-level diff that tracks added, removed, and changed fields at nested levels provides useful visibility into what changed between submissions.
- **Solution:** Implemented a recursive diff algorithm that compares JSON content between the current and previous version, producing a human-readable summary showing field-level changes with dot-notation paths (e.g., `section.subsection: changed`).

## 8. Notification Frequency Control Semantics
- **Question:** The prompt specifies "once per 10 minutes for the same event and object" but does not define behavior when the throttle is hit — should the notification be queued or silently dropped?
- **Understanding:** For a middle platform, silently dropping duplicate notifications within the throttle window is acceptable. The event itself is not lost — the underlying data change persists — only the notification is suppressed.
- **Solution:** `NotificationService.send_notification` checks a `NotificationFrequencyLog` table. If the same `(recipient_id, event_type, object_id)` combination was sent within the last 10 minutes, the notification is silently skipped. The frequency log is updated on each successful send.

## 9. Field-Level Encryption Algorithm
- **Question:** The prompt requires "field-level encryption" for sensitive data but does not specify the exact algorithm.
- **Understanding:** Fernet symmetric encryption (based on AES-128-CBC + HMAC-SHA256) from the `cryptography` library provides a well-tested, easy-to-use solution for field-level encryption with built-in integrity verification.
- **Solution:** Created a custom SQLAlchemy `TypeDecorator` (`EncryptedString`) that transparently encrypts on write and decrypts on read. Applied to `User.phone_number` and `User.id_number`. Encryption key is loaded from the `ENCRYPTION_KEY` environment variable.

## 10. Audit Log Immutability
- **Question:** The prompt requires an "immutable audit table" but does not specify enforcement mechanism.
- **Understanding:** At the application level, immutability is enforced by only exposing append operations — no update or delete endpoints or repository methods exist for the audit log. Read access is restricted to admin users only.
- **Solution:** `AuditService` only has `log_action` and `log_access` methods (inserts). The `AuditLog` router only exposes `GET` endpoints (list and detail) restricted to admin role. No `PUT`, `PATCH`, or `DELETE` endpoints exist.
