# Shiva Enterprises — Phase 2 E-Commerce Architecture

**Status:** Phase 2 architecture baseline  
**Branch:** `feature/phase-2-ecommerce-architecture`  
**Base:** `main`  
**Decision record:** Full e-commerce + WhatsApp; public product pricing; Super Admin + Excel/CSV + approved supplier/catalogue imports; Razorpay + Cash on Delivery.

## 1. Goals and non-goals

### Goals
- Preserve the existing service-booking, technician, material-estimate, customer and Django administration workflows.
- Add a product-commerce domain without breaking the existing `portal.Product` inventory used by service estimates.
- Provide a public catalogue with searchable categories, brands, filters, product detail pages, comparison, wishlist and cart.
- Support checkout with Razorpay online payment and Cash on Delivery (COD).
- Keep WhatsApp inquiry and quotation requests available alongside checkout.
- Give authorized staff a Super Admin workspace for products, brands, categories, images, documents, prices, imports, orders and inquiries.
- Support controlled bulk imports and source/verification tracking.
- Keep GitHub Pages as static frontend hosting and Django REST Framework as the trusted API/backend.

### Non-goals for the first commerce release
- Do not store card details or UPI PINs.
- Do not auto-publish unverified scraped/imported product data.
- Do not promise live inventory synchronization with suppliers until a supplier integration is configured.
- Do not claim brand authorization or dealership without evidence.
- Do not replace the existing site wholesale or remove existing service modules.

## 2. Confirmed business decisions

| Decision | Selected |
|---|---|
| Selling model | Full e-commerce + WhatsApp inquiry |
| Public pricing | Prices visible to visitors |
| Product operations | Super Admin + Excel/CSV bulk import + approved catalogue import |
| Checkout payments | Razorpay online payment + Cash on Delivery |
| Currency | INR (₹) |
| Tax | Configurable GST per product; clearly show inclusive/exclusive treatment |
| Business WhatsApp | +91 9259599151 |

**Pricing rule:** The public API returns selling price, MRP (when supplied), discount and GST display treatment. Purchase cost, supplier cost, margin and internal price history are staff-only fields. Price-on-request can remain available for selected products even though the default catalogue policy is public pricing.

**Payment rule:** Razorpay is the online payment provider, subject to merchant account onboarding and production keys. COD is a separate order payment method. Never mark an online order paid based only on the browser redirect; verify Razorpay signatures and payment status server-side/webhook-side. COD orders remain unpaid until staff records collection. Do not store card numbers, CVV, UPI PIN or banking credentials.

## 3. Existing architecture to preserve

- Main static website: HTML/CSS/JavaScript.
- Customer portal: React 19 + TypeScript + Vite.
- Backend: Django 5.2.7 + Django REST Framework.
- Existing data: SQLite for local development; PostgreSQL intended for production.
- Frontend deployment: GitHub Pages under the repository subpath `/shiva.github.io/`.
- Backend deployment: existing Render configuration; inspect live service and environment before any deployment or paid resource changes.
- Existing `portal.Product` is used by service estimates and stock movements. Do not repurpose or remove it in the first commerce migration.
- Existing service booking, technician, offers, estimates, invoices and customer features remain in place.

## 4. Target logical architecture

```text
Public Storefront (React/Vite on GitHub Pages)
  |-- Home, category, brand, search, product details
  |-- Compare, wishlist, cart, checkout, order status
  |-- WhatsApp inquiry and quotation request
  |
  v HTTPS REST API (Django REST Framework on Render)
  |-- Public catalogue API
  |-- Authenticated customer API
  |-- Super Admin / staff API (RBAC)
  |-- Cart, order and checkout API
  |-- Razorpay order creation + webhook verification
  |-- Import validation and approval jobs
  |
  +--> PostgreSQL (authoritative business data)
  +--> Object storage (product images and PDF datasheets)
  +--> WhatsApp Click-to-Chat (customer-initiated handoff)
```

GitHub Pages is static hosting only. No Django, database credentials, payment secrets or privileged admin operations may be placed in frontend code. The browser must never be trusted to calculate authoritative prices, taxes, stock reservation or payment state.

## 5. Commerce data model

Introduce the commerce domain additively. Suggested Django entities and responsibilities:

| Entity | Important fields / purpose |
|---|---|
| Brand | name, slug, logo, description, active, source/authorization note |
| ProductCategory | name, slug, parent, image, description, display order, active |
| CommerceProduct | SKU, slug, name, brand, category, model, descriptions, status, warranty, country of origin, dimensions/weight, SEO fields |
| ProductImage | product, file, alt text, sort order, is_primary, source URL/rights note |
| ProductSpecification | product, group, key, value, unit, sort order |
| ProductDocument | product, title, document type, PDF file, source URL |
| ProductPrice | product, MRP, selling price, GST rate, tax display mode, effective dates |
| ProductPriceAudit | product, old/new values, changed by, reason, timestamp; staff-only |
| ProductSource | product, source URL/name, source type, captured date, verification state |
| ImportBatch / ImportRow | uploaded file, column mapping, validation results, duplicates, approval state, error report |
| Cart / CartItem | customer or guest token, product, quantity, price snapshot for display |
| Order / OrderItem | order number, customer, address snapshot, item/price/tax snapshots, totals, status |
| Payment | provider, provider order/payment IDs, amount, status, signature verification, timestamps |
| Inquiry / InquiryItem | contact, products, quantity, message, source page, status, follow-up owner |
| WishlistItem | customer, product |

Use Decimal fields for all money values. Store order-line price and tax snapshots so historic orders do not change when catalogue prices are edited. Use database constraints for unique SKU/slug and positive quantities. Use soft deactivation/archive for products referenced by orders. Maintain the legacy `portal.Product` during the transition; define an explicit mapping/synchronization plan before any consolidation.

## 6. Product and catalogue lifecycle

1. Staff creates a product manually or uploads a supplier/manufacturer spreadsheet.
2. Import parser validates required fields, SKU/model duplicates, numeric price/GST, category and brand mapping, image references and file types.
3. Imported records enter **Draft / Needs Review**.
4. Product manager verifies model, specs, image rights/source, warranty, public price and tax treatment.
5. Authorized staff publishes the product.
6. Public API exposes only active, published fields.
7. Price changes create a staff-only audit record.
8. Product deactivation hides it from new purchases but preserves order history.

Never invent specifications, stock or market prices. A blank or unverified price should use a clear “Price on request” state, not a fabricated amount. Do not hotlink manufacturer images without permission; use licensed/authorized images or admin-uploaded assets.

## 7. Public storefront and customer journeys

### Main routes
- `/` — homepage
- `/shop` — all products
- `/category/:slug` — category and subcategory
- `/brand/:slug` — brand catalogue
- `/product/:slug` — product detail
- `/compare` — compare up to four products
- `/wishlist` — saved products
- `/cart` — cart
- `/checkout` — delivery and payment
- `/order/:orderNumber` — authenticated order details/status
- `/account/*` — customer profile, addresses and orders

### Catalogue behaviour
- Search name, SKU, model, brand and indexed specifications.
- Filter by category, brand, price range, availability and relevant technical attributes.
- Sort by relevance, newest, price low-high and price high-low.
- Product cards show image, brand, model, public price, MRP/discount only when valid, GST treatment and availability.
- Product detail shows gallery, technical specifications, warranty, documents, related products, Add to Cart, Request Quote and WhatsApp buttons.
- Compare up to four products using normalized specification keys where possible.

### Checkout
- Validate address, serviceable delivery rules, current product status, price, tax and stock on the server.
- Recalculate totals server-side; never trust browser-supplied totals.
- Create immutable order and line-item snapshots.
- Offer Razorpay or COD where the product/order is eligible.
- Show order confirmation and send/store the order reference.
- For COD, apply configurable COD eligibility/limits and mark payment pending.
- Do not promise shipping rates, delivery dates or stock unless configured and verified.

## 8. Razorpay + COD payment workflow

### Razorpay
1. Authenticated/guest checkout submits cart and address.
2. Backend revalidates items, stock, prices and GST.
3. Backend creates a pending order and Razorpay order using secret credentials held only on the server.
4. Frontend opens Razorpay Checkout using the public key ID and server-created order ID.
5. Frontend sends returned payment identifiers/signature to backend.
6. Backend verifies signature and independently verifies payment status.
7. Webhook endpoint verifies webhook signature using the webhook secret and handles duplicate events idempotently.
8. Only a verified successful payment transitions order to paid/confirmed.
9. Failed/cancelled payments remain unpaid and allow a safe retry.

### Cash on Delivery
1. Backend validates COD availability and order eligibility.
2. Create order with payment method COD and payment status pending.
3. Confirm order according to the configured business workflow.
4. Staff records collection after delivery; preserve who/when audit data.

### Secrets and compliance
- Keep Razorpay key secret and webhook secret in Render environment variables.
- Never commit secrets or expose them in Vite variables.
- Only the Razorpay public key ID may be sent to the browser.
- Do not store card details, CVV, UPI PIN or credentials.
- Use HTTPS and idempotent webhook processing.
- Test with Razorpay test mode before production activation.

## 9. Super Admin and permissions

Create a branded admin workspace, backed by Django permissions/RBAC:
- Super Admin: all configuration and user permissions.
- Product Manager: products, brands, categories, images, specs and imports.
- Pricing Manager: public prices, GST and price audit.
- Sales Manager: inquiries, quotations and orders.
- Operations/Staff: permitted order and stock updates.

Admin modules:
- Dashboard and activity overview.
- Product CRUD and bulk actions.
- Brand/category CRUD.
- Image gallery and PDF documents.
- Price/GST editor and audit history.
- Excel/CSV import wizard with preview, mapping, validation and downloadable errors.
- Import approval queue.
- Orders, payment status and fulfilment.
- Customer inquiries and follow-ups.
- Staff/users and permission management.
- Site settings, contact details and WhatsApp number.

Protect every privileged API endpoint server-side. Hiding a frontend button is not authorization.

## 10. WhatsApp inquiry format

Use Click-to-Chat with the configured business number +91 9259599151. URL-encode messages.

Product inquiry message:
"Hello Shiva Enterprises, I am interested in:
Product: {name}
Brand: {brand}
Model: {model}
Displayed price: {public price or Price on request}
Quantity: {quantity}
Link: {canonical product URL}
Please share availability, final quotation, GST and delivery details."

WhatsApp is an inquiry channel, not a substitute for order/payment records. Also save an inquiry record when the customer submits the on-site inquiry form.

## 11. API boundary (proposed)

Public:
- `GET /api/v1/catalog/products/`
- `GET /api/v1/catalog/products/{slug}/`
- `GET /api/v1/catalog/categories/`
- `GET /api/v1/catalog/brands/`
- `GET /api/v1/catalog/search/`
- `POST /api/v1/inquiries/`

Customer:
- `GET/POST /api/v1/cart/`
- `POST /api/v1/checkout/`
- `GET /api/v1/orders/`
- `GET /api/v1/orders/{order_number}/`
- `GET/POST /api/v1/wishlist/`

Staff/admin:
- `/api/v1/admin/products/`
- `/api/v1/admin/brands/`
- `/api/v1/admin/categories/`
- `/api/v1/admin/imports/`
- `/api/v1/admin/orders/`
- `/api/v1/admin/inquiries/`
- `/api/v1/admin/prices/`

Payments:
- `POST /api/v1/payments/razorpay/create-order/`
- `POST /api/v1/payments/razorpay/verify/`
- `POST /api/v1/payments/razorpay/webhook/`

All routes are proposed contracts; implement serializers, permissions, validation, pagination, filtering, tests and API documentation before connecting the UI. Use a versioned API and consistent error responses.

## 12. Security, privacy and reliability

- Server-side authentication and RBAC for every admin endpoint.
- Secure password handling; no plaintext passwords.
- HTTPS, CORS allowlist, CSRF protections appropriate to auth method, rate limits and input validation.
- Validate uploaded MIME type, extension, size and image dimensions; randomize storage names.
- Keep private supplier cost, margin and price audit out of public serializers.
- Do not expose customer personal information to public endpoints.
- Avoid storing payment card or banking secrets.
- Use database transactions for checkout, inventory reservation and payment state transitions.
- Make webhooks idempotent and log payment/order state transitions.
- Add backup/restore and monitoring before production launch.
- Add privacy, shipping, cancellation, returns/refund and terms pages before taking live orders.

## 13. Deployment and environment plan

- Preserve the existing GitHub Pages path/base URL `/shiva.github.io/`.
- Frontend API base URL must be configured at build time, not hardcoded to a developer machine.
- Backend secrets live in Render environment variables only.
- Use PostgreSQL in production; keep SQLite available for local development if current settings support it.
- Store media in object storage (e.g. Cloudinary/S3-compatible) rather than committing uploads to Git.
- Configure allowed hosts, CORS, CSRF trusted origins, media storage and webhook URLs explicitly.
- Do not create paid Render resources or switch production services without owner approval.
- Run migrations and backup before deployment.
- Use preview/staging configuration and a rollback plan.

## 14. Implementation sequence after this architecture

1. Confirm current Django settings, installed apps, migrations and production database backup status.
2. Add commerce entities additively; do not alter legacy service Product semantics.
3. Create migrations and model/API tests.
4. Add public catalogue serializers and read-only endpoints.
5. Add admin CRUD, permissions, image/document handling and audit.
6. Add import wizard and approval workflow.
7. Build React storefront and product pages.
8. Add cart, order snapshots and inventory validation.
9. Add Razorpay test-mode and COD flows with webhook tests.
10. Add WhatsApp inquiry, customer order history and admin order operations.
11. Run full regression tests for existing bookings, estimates, technicians and stock movements.
12. Deploy to staging, obtain owner acceptance, then production.

## 15. Acceptance criteria

- Existing service booking and technician workflows continue to work.
- Published product prices are visible and tax treatment is unambiguous.
- Admin can add/edit/deactivate products, brands and categories.
- Admin can upload multiple images and datasheet PDFs.
- Excel/CSV import validates and previews before publishing.
- Customer can search, filter, compare, add to cart and submit an order.
- Server recalculates all order totals and stores price/tax snapshots.
- COD orders are created as payment-pending.
- Razorpay orders are marked paid only after verified signature/payment/webhook.
- WhatsApp product inquiries contain accurate product details and link.
- Admin-only costs and secrets never appear in public API or frontend bundle.
- All new and existing workflows pass automated and manual regression tests.
- No production data or paid infrastructure is changed without backup and explicit approval.
