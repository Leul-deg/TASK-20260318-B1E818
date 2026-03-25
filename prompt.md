# Original Task Prompt

**Task ID:** TASK-20260318-B1E818

Implement a "Offline Retail Checkout and Entrepreneurship Project Incubation Operation Middle Platform API". The system provides unified resource domain capabilities for cashiers, store managers, project applicants, reviewers, and operation administrators:

- **Product and POS Retrieval**: Supports barcode/pinyin/internal code quick matching and adding to the shopping cart.
- **Order Domain**: Supports whole-order/item discounts, promotion rule calculations (e.g., spend-and-save, buy-and-get, tiered pricing, purchase limits), and abstracts receipt printing capabilities.
- **Payment**: Only offline accounting is performed, recording multiple payment methods such as cash, bank cards, and stored value, with split payment support.
- **After-Sales Domain**: Supports returns/exchanges and reverse settlements, requiring traceability to the original order and idempotency for the same refund request.
- **Project Lifecycle Domain**: Supports creation, editing, submission for review, rejection and resubmission, and deactivation. Version numbers increment with each submission, and difference summaries are retained.
- **Notification Center**: Uses in-site messages and in-process event subscriptions as default channels. Triggers based on events such as pending approvals, contract expirations, and budget alerts. Frequency control limits reminders to once per 10 minutes for the same event and object, with delivery and read receipt semantics.

The backend uses **FastAPI** to host resource-level interfaces with domain and permission boundaries, **SQLAlchemy** to manage transaction consistency, and **PostgreSQL** for storage to support single-machine Docker offline operation. Core data models include:

- Product, Order/Order Line, Promotion Rule, Payment Record, After-Sales Order, Project/Project Version, Attachment, Notification, Feature Definition/Feature Value, Operation Configuration, and Audit Log.

Key constraints include:

- Unique index for usernames; passwords must be at least 8 characters and stored with strong hashing.
- Account locked for 15 minutes after 5 consecutive failed login attempts.
- Orders automatically voided if not settled within 30 minutes of creation.
- Returns allowed within 7 days of transaction, with the refund amount not exceeding the original order amount.
- Attachments limited to PDF/JPG/PNG formats, with a maximum file size of 20MB per file. File fingerprints are saved for integrity verification.

Sensitive fields (e.g., ID numbers, contact information) are stored with field-level encryption, and access logs are recorded. Critical operations (e.g., login, permission changes, shift scheduling/returns/exchanges/reverse settlements) are written to an immutable audit table.

The feature library supports sliding window statistics, frequency, and correlation calculations for online/offline processing. Feature values are stored in hot/cold layers based on TTL, with consistency verification and lineage tracking. Operation analysis interfaces aggregate daily metrics such as transaction volume, conversion rates, activity, and dispute rates, supporting export functionality. Configuration changes support gradual rollout and one-click rollback.
