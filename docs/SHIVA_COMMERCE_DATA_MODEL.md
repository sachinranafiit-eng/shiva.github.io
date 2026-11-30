# Shiva Enterprises Commerce Data Model

This document supplements `SHIVA_PHASE2_ARCHITECTURE.md`. It is a logical model, not an applied database migration.

## Core relationships

```mermaid
erDiagram
  BRAND ||--o{ COMMERCE_PRODUCT : supplies
  PRODUCT_CATEGORY ||--o{ COMMERCE_PRODUCT : classifies
  PRODUCT_CATEGORY ||--o{ PRODUCT_CATEGORY : parent_of
  COMMERCE_PRODUCT ||--o{ PRODUCT_IMAGE : has
  COMMERCE_PRODUCT ||--o{ PRODUCT_SPECIFICATION : defines
  COMMERCE_PRODUCT ||--o{ PRODUCT_DOCUMENT : provides
  COMMERCE_PRODUCT ||--o{ PRODUCT_PRICE : priced_by
  COMMERCE_PRODUCT ||--o{ PRODUCT_SOURCE : verified_from
  COMMERCE_PRODUCT ||--o{ PRODUCT_PRICE_AUDIT : audited
  IMPORT_BATCH ||--o{ IMPORT_ROW : contains
  USER ||--o{ CART : owns
  CART ||--o{ CART_ITEM : contains
  COMMERCE_PRODUCT ||--o{ CART_ITEM : selected
  USER ||--o{ CUSTOMER_ORDER : places
  CUSTOMER_ORDER ||--o{ ORDER_ITEM : contains
  CUSTOMER_ORDER ||--o{ PAYMENT : paid_through
  USER ||--o{ WISHLIST_ITEM : saves
  COMMERCE_PRODUCT ||--o{ WISHLIST_ITEM : saved
  INQUIRY ||--o{ INQUIRY_ITEM : includes
  COMMERCE_PRODUCT ||--o{ INQUIRY_ITEM : requested
```

## Entity definitions

### Brand
- `id` primary key
- `name`, unique `slug`
- `description`, optional `logo`
- `active`, `display_order`
- `authorization_note` (informational; never imply authorized dealership without evidence)
- `created_at`, `updated_at`

### ProductCategory
- `id`, `name`, unique `slug`
- nullable self-FK `parent`
- `description`, optional `image`
- `active`, `display_order`
- `created_at`, `updated_at`

### CommerceProduct
- `id`, unique `sku`, unique `slug`
- `name`, `model_number`, nullable FKs `brand` and `category`
- `short_description`, `description`
- `warranty_text`, `country_of_origin`
- `weight`, `length`, `width`, `height` (nullable decimal values and units)
- `stock_quantity`, `reserved_quantity`, `track_inventory`
- `status`: draft, review, published, inactive, archived
- `featured`, `seo_title`, `seo_description`
- `created_at`, `updated_at`, `published_at`
- Computed available stock must never be negative.

### ProductImage / ProductDocument / ProductSpecification
- Images: product FK, file, alt text, source URL/rights note, primary flag, sort order.
- Documents: product FK, title, type (datasheet/manual/installation/warranty/other), PDF file, source URL, verification status.
- Specifications: product FK, group, key, value, unit, normalized key and sort order.
- Enforce at most one primary image per product using a conditional unique constraint where supported.

### ProductPrice and ProductPriceAudit
- Price: product FK, MRP decimal, selling price decimal, GST rate decimal, tax mode (inclusive/exclusive), optional effective-from/to, active.
- Audit: product FK, old/new MRP and selling price, old/new GST, reason, actor, timestamp.
- Purchase cost and supplier cost belong in restricted supplier/cost records, not public product serializers.
- Use Decimal and validate non-negative prices; selling price must not exceed MRP unless explicitly allowed by a documented promotion rule.

### ProductSource
- Product FK, source type (manufacturer, authorized distributor, supplier upload, manual), source name, source URL, captured date, verification state, reviewer and review timestamp.
- Record image rights/source independently from product data source when needed.

### ImportBatch and ImportRow
- Batch: uploaded file, uploaded by, source, mapping JSON, status, created/finished timestamps.
- Row: batch FK, row number, raw row data, normalized data, validation errors, duplicate match, status.
- Import statuses: uploaded, validating, needs_review, approved, importing, completed, failed, cancelled.
- Never publish rows automatically by default. Support downloadable row-level errors.

### Cart and CartItem
- Cart: nullable user FK plus secure guest token hash, status, timestamps.
- Cart item: cart FK, product FK, quantity, selected-at price snapshot for display only.
- Checkout must re-fetch current price and availability; cart snapshot is not authoritative.

### CustomerOrder and OrderItem
- Order: unique public order number, customer FK nullable for guest orders, contact details and delivery address snapshot, status, payment method, payment status, subtotal, discount, tax total, shipping, grand total, timestamps.
- Order item: order FK, product FK nullable with protected snapshot semantics, SKU/name/model/brand snapshots, quantity, unit price, discount, GST rate, tax amount and line total.
- Store money as Decimal. Do not recalculate old order lines from current product prices.
- Define cancellation, return and refund statuses before live launch.

### Payment
- Order FK, provider (razorpay/cod), provider order/payment IDs, amount, currency, state, signature verified flag, provider payload reference (avoid storing unnecessary sensitive data), timestamps.
- Unique provider event/payment IDs for idempotency.
- COD is represented as pending collection; record collection actor/time/reference separately.

### Inquiry and InquiryItem
- Inquiry: customer name, phone, email, message, source page, status, assigned staff, follow-up date, created timestamp.
- Inquiry item: inquiry FK, nullable product FK, product name/SKU/model snapshots, quantity, displayed price snapshot.
- WhatsApp click-to-chat is a handoff; web inquiry form should create durable inquiry records.

### WishlistItem
- User FK and product FK, created timestamp, unique pair constraint.

## Indexing and constraints
- Unique indexes: product SKU, product slug, brand slug, category slug, order number.
- Search indexes: product name, model number, SKU, brand/category and selected normalized specification fields.
- Filtering indexes: product status, brand, category, selling price, created date.
- Positive quantity constraints for cart/order/inquiry items.
- Non-negative monetary values.
- Use transaction.atomic for order creation and stock reservation.
- Use select_for_update or an equivalent concurrency-safe inventory strategy during checkout.
- Apply pagination to all product, order and inquiry list endpoints.

## Migration strategy
1. Back up production database and inspect actual current migrations.
2. Add new commerce models in a separate Django app (suggested name: `commerce`).
3. Keep `portal.Product` unchanged for service estimates and stock movements.
4. Add explicit legacy-product mapping by SKU only after data profiling; do not silently merge records.
5. Create and test migrations against a copy of production data.
6. Add serializers and read-only public catalogue APIs.
7. Add staff APIs and permissions.
8. Add cart/order/payment models and tests.
9. Only consider product inventory unification after a separately reviewed migration plan.

## Open implementation checks
- Confirm actual configured production database and backup procedure.
- Confirm current authentication method and guest checkout policy.
- Confirm delivery zones, shipping charge rules, COD eligibility and cancellation/return policy.
- Confirm Razorpay merchant account, test keys and webhook configuration.
- Confirm object storage provider and file-size limits.
