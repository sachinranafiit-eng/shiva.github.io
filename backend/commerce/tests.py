from django.test import TestCase
from rest_framework.test import APIClient
from .models import Brand, ProductCategory, CommerceProduct, Inquiry

class CommerceCatalogTests(TestCase):
    def setUp(self):
        self.brand = Brand.objects.create(name='Example CCTV')
        self.category = ProductCategory.objects.create(name='CCTV Cameras')
        self.product = CommerceProduct.objects.create(sku='TEST-CAM-001', name='Test IP Camera', brand=self.brand, category=self.category, selling_price='2499.00', gst_rate='18', status='published')
        self.client = APIClient()

    def test_public_product_api_only_exposes_published_products(self):
        CommerceProduct.objects.create(sku='DRAFT-001', name='Draft camera', status='draft')
        response = self.client.get('/api/commerce/products/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['sku'], 'TEST-CAM-001')
        self.assertNotIn('cost_price', response.data['results'][0])

    def test_filter_by_brand_and_search(self):
        response = self.client.get('/api/commerce/products/?brand=example-cctv&search=IP')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)

    def test_customer_inquiry_captures_product_snapshot(self):
        response = self.client.post('/api/commerce/inquiries/', {'customer_name': 'Test Customer', 'phone': '9876543210', 'product': self.product.id, 'quantity': 2}, format='json')
        self.assertEqual(response.status_code, 201)
        inquiry = Inquiry.objects.get(pk=response.data['id'])
        self.assertEqual(inquiry.product_name_snapshot, self.product.name)
        self.assertEqual(inquiry.model_snapshot, '')

    def test_invalid_phone_is_rejected(self):
        response = self.client.post('/api/commerce/inquiries/', {'customer_name': 'Test Customer', 'phone': '123', 'product': self.product.id}, format='json')
        self.assertEqual(response.status_code, 400)


import uuid
from django.contrib.auth.models import User
from .models import ShoppingCart, CartItem, CommerceOrder

class CommerceCartCheckoutTests(TestCase):
    def setUp(self):
        self.product = CommerceProduct.objects.create(sku='CART-001', name='Cart IP Camera', selling_price='1000.00', gst_rate='18', status='published', track_inventory=True, stock_quantity=5)
        self.cart = ShoppingCart.objects.create(guest_token=uuid.uuid4())
        self.client = APIClient()

    def test_guest_cart_returns_token_and_adds_product(self):
        response = self.client.get('/api/commerce/cart/')
        self.assertEqual(response.status_code, 200)
        token = response.data['cart_token']
        response = self.client.post('/api/commerce/cart/', {'cart_token': token, 'product_id': self.product.id, 'quantity': 2}, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['item_count'], 2)

    def test_cod_checkout_reprices_and_reduces_tracked_stock(self):
        CartItem.objects.create(cart=self.cart, product=self.product, quantity=2)
        response = self.client.post('/api/commerce/checkout/', {
            'cart_token': str(self.cart.guest_token) if self.cart.guest_token else None,
            'customer_name': 'Test Buyer', 'phone': '9876543210', 'address_line1': '1 Test Road',
            'city': 'Dehradun', 'state': 'Uttarakhand', 'postal_code': '248001', 'country': 'India', 'payment_method': 'cod'
        }, format='json', HTTP_X_CART_TOKEN=str(self.cart.guest_token) if self.cart.guest_token else '')
        self.assertEqual(response.status_code, 201)
        order = CommerceOrder.objects.get(order_number=response.data['order']['order_number'])
        self.assertEqual(order.grand_total, 2360)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 3)
        self.assertEqual(order.payment_status, 'cod_due')

    def test_razorpay_checkout_is_not_falsely_marked_paid(self):
        CartItem.objects.create(cart=self.cart, product=self.product, quantity=1)
        response = self.client.post('/api/commerce/checkout/', {
            'customer_name': 'Test Buyer', 'phone': '9876543210', 'address_line1': '1 Test Road',
            'city': 'Dehradun', 'state': 'Uttarakhand', 'postal_code': '248001', 'payment_method': 'razorpay'
        }, format='json', HTTP_X_CART_TOKEN=str(self.cart.guest_token) if self.cart.guest_token else '')
        self.assertEqual(response.status_code, 503)
        self.assertFalse(CommerceOrder.objects.exists())


from django.core.files.uploadedfile import SimpleUploadedFile
from .models import ProductImportBatch, ProductSource

class CommerceCsvImportExportTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(username='catalog-admin', password='test-pass-123', is_staff=True)
        self.client = APIClient()
        self.client.force_authenticate(user=self.admin)

    def test_csv_upload_stages_rows_without_publishing(self):
        payload = b'sku,name,brand,category,selling_price,gst_rate,source_url\\nCSV-001,Demo Camera,Demo Brand,CCTV,1250,18,https://manufacturer.example/product\\n'
        upload = SimpleUploadedFile('catalog.csv', payload, content_type='text/csv')
        response = self.client.post('/api/commerce/admin/imports/', {'file': upload}, format='multipart')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['valid_rows'], 1)
        self.assertFalse(CommerceProduct.objects.filter(sku='CSV-001').exists())

    def test_approved_import_creates_draft_and_unverified_source(self):
        payload = b'sku,name,brand,category,selling_price,gst_rate,source_url\\nCSV-002,Demo Camera,Demo Brand,CCTV,1250,18,https://manufacturer.example/product\\n'
        upload = SimpleUploadedFile('catalog.csv', payload, content_type='text/csv')
        staged = self.client.post('/api/commerce/admin/imports/', {'file': upload}, format='multipart')
        batch_id = staged.data['id']
        approved = self.client.post(f'/api/commerce/admin/imports/{batch_id}/', {}, format='json')
        self.assertEqual(approved.status_code, 200)
        product = CommerceProduct.objects.get(sku='CSV-002')
        self.assertEqual(product.status, 'draft')
        self.assertEqual(product.selling_price, 1250)
        self.assertEqual(ProductSource.objects.get(product=product).verification_status, 'unverified')

    def test_invalid_csv_row_cannot_be_approved(self):
        payload = b'sku,name,selling_price\\nCSV-003,Demo Camera,not-a-number\\n'
        upload = SimpleUploadedFile('bad.csv', payload, content_type='text/csv')
        staged = self.client.post('/api/commerce/admin/imports/', {'file': upload}, format='multipart')
        self.assertEqual(staged.data['invalid_rows'], 1)
        approved = self.client.post(f"/api/commerce/admin/imports/{staged.data['id']}/", {}, format='json')
        self.assertEqual(approved.status_code, 400)
        self.assertFalse(CommerceProduct.objects.filter(sku='CSV-003').exists())

    def test_export_is_staff_only_and_contains_no_cost_fields(self):
        response = self.client.get('/api/commerce/admin/export/')
        self.assertEqual(response.status_code, 200)
        self.assertIn('sku,name,brand,category', response.content.decode('utf-8'))
        self.assertNotIn('cost_price', response.content.decode('utf-8'))
