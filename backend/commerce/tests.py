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
