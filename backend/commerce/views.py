import csv, io
from decimal import Decimal, InvalidOperation
from django.http import HttpResponse
from django.utils import timezone
from django.db.models import Q
from django.db import transaction
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.exceptions import ValidationError
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils.crypto import get_random_string
from uuid import UUID
from rest_framework import generics, viewsets, filters
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.throttling import AnonRateThrottle
from .models import Brand, ProductCategory, CommerceProduct, Inquiry, ShoppingCart, CartItem, WishlistItem, CommerceOrder, ProductImportBatch, ProductSource, ProductPriceAudit
from .serializers import BrandSerializer, ProductCategorySerializer, CommerceProductSerializer, InquiryCreateSerializer, CartItemInputSerializer, CartQuantitySerializer, CheckoutSerializer, OrderSerializer, WishlistSerializer
from .checkout import build_order

class CommerceCatalogThrottle(AnonRateThrottle):
    rate = '30/hour'

class PublicBrandViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = BrandSerializer
    permission_classes = [AllowAny]
    queryset = Brand.objects.filter(active=True).order_by('display_order', 'name')
    lookup_field = 'slug'

class PublicCategoryViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ProductCategorySerializer
    permission_classes = [AllowAny]
    queryset = ProductCategory.objects.filter(active=True).order_by('display_order', 'name')
    lookup_field = 'slug'

class PublicProductViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = CommerceProductSerializer
    permission_classes = [AllowAny]
    lookup_field = 'slug'
    filter_backends = [filters.OrderingFilter]
    ordering_fields = ['name', 'selling_price', 'created_at']
    ordering = ['name']

    def get_queryset(self):
        qs = CommerceProduct.objects.filter(status='published').select_related('brand', 'category').prefetch_related('images', 'specifications', 'documents')
        params = self.request.query_params
        search = params.get('search', '').strip()
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(model_number__icontains=search) | Q(sku__icontains=search) | Q(brand__name__icontains=search) | Q(short_description__icontains=search))
        if params.get('category'):
            qs = qs.filter(Q(category__slug=params['category']) | Q(category__name__iexact=params['category']))
        if params.get('brand'):
            qs = qs.filter(Q(brand__slug=params['brand']) | Q(brand__name__iexact=params['brand']))
        if params.get('min_price'):
            qs = qs.filter(selling_price__gte=params['min_price'], price_mode='public')
        if params.get('max_price'):
            qs = qs.filter(selling_price__lte=params['max_price'], price_mode='public')
        if params.get('featured') == 'true':
            qs = qs.filter(featured=True)
        return qs

class CreateInquiryView(generics.CreateAPIView):
    serializer_class = InquiryCreateSerializer
    permission_classes = [AllowAny]
    throttle_classes = [CommerceCatalogThrottle]

class AdminInquiryViewSet(viewsets.ModelViewSet):
    queryset = Inquiry.objects.select_related('product', 'assigned_to').all()
    permission_classes = [IsAdminUser]
    http_method_names = ['get', 'patch', 'head', 'options']
    serializer_class = InquiryCreateSerializer


class CartMixin:
    def get_cart(self, request, create=False):
        if request.user.is_authenticated:
            cart, _ = ShoppingCart.objects.get_or_create(user=request.user, is_active=True, defaults={'guest_token': None})
            return cart
        token = request.headers.get('X-Cart-Token') or request.data.get('cart_token')
        if token:
            try: token = UUID(str(token))
            except (ValueError, TypeError): raise ValidationError({'cart_token': 'Invalid cart token.'})
            cart = ShoppingCart.objects.filter(guest_token=token, is_active=True, user__isnull=True).first()
            if cart: return cart
            if not create: raise ValidationError({'cart_token': 'Cart not found or expired.'})
        elif not create:
            raise ValidationError({'cart_token': 'Send the cart_token returned when your guest cart was created.'})
        cart = ShoppingCart.objects.create(guest_token=token or __import__('uuid').uuid4())
        return cart

    def cart_payload(self, cart):
        rows=[]; subtotal=0
        for item in cart.items.select_related('product').all():
            p=item.product
            line=float(p.selling_price or 0)*item.quantity
            subtotal += line
            rows.append({'id':item.id,'product_id':p.id,'sku':p.sku,'name':p.name,'slug':p.slug,'quantity':item.quantity,'unit_price':p.selling_price,'line_subtotal':round(line,2),'image':p.images.filter(is_primary=True).values_list('image',flat=True).first()})
        return {'cart_token':str(cart.guest_token) if cart.guest_token else None,'items':rows,'item_count':sum(x['quantity'] for x in rows),'subtotal':round(subtotal,2)}

class CartView(CartMixin, APIView):
    permission_classes = [AllowAny]
    def get(self, request):
        cart=self.get_cart(request, create=True)
        return Response(self.cart_payload(cart))
    def post(self, request):
        cart=self.get_cart(request, create=True)
        data=CartItemInputSerializer(data=request.data); data.is_valid(raise_exception=True)
        product=CommerceProduct.objects.filter(pk=data.validated_data['product_id'],status='published',price_mode='public',selling_price__isnull=False).first()
        if not product: raise ValidationError({'product':'Product is not available for purchase.'})
        qty=data.validated_data['quantity']
        if qty < product.minimum_order_quantity: raise ValidationError({'quantity':f'Minimum order quantity is {product.minimum_order_quantity}.'})
        item,created=CartItem.objects.get_or_create(cart=cart,product=product,defaults={'quantity':qty})
        if not created:
            item.quantity += qty
            if item.quantity > 1000: raise ValidationError({'quantity':'Maximum quantity per product is 1000.'})
            item.save(update_fields=['quantity','updated_at'])
        response= self.cart_payload(cart)
        return Response(response,status=status.HTTP_201_CREATED)
    def delete(self, request):
        cart=self.get_cart(request)
        cart.items.all().delete()
        return Response(self.cart_payload(cart))

class CartItemView(CartMixin, APIView):
    permission_classes=[AllowAny]
    def patch(self, request, item_id):
        cart=self.get_cart(request)
        item=CartItem.objects.filter(cart=cart,pk=item_id).select_related('product').first()
        if not item: return Response({'detail':'Cart item not found.'},status=404)
        data=CartQuantitySerializer(data=request.data); data.is_valid(raise_exception=True)
        qty=data.validated_data['quantity']
        if qty < item.product.minimum_order_quantity: raise ValidationError({'quantity':f'Minimum order quantity is {item.product.minimum_order_quantity}.'})
        item.quantity=qty; item.save(update_fields=['quantity','updated_at'])
        return Response(self.cart_payload(cart))
    def delete(self, request, item_id):
        cart=self.get_cart(request)
        CartItem.objects.filter(cart=cart,pk=item_id).delete()
        return Response(self.cart_payload(cart))

class CheckoutView(CartMixin, APIView):
    permission_classes=[AllowAny]
    def post(self, request):
        data=CheckoutSerializer(data=request.data); data.is_valid(raise_exception=True)
        values=data.validated_data
        if values['payment_method']=='razorpay':
            return Response({'detail':'Razorpay checkout will be enabled after the merchant key and webhook configuration is added securely.'},status=status.HTTP_503_SERVICE_UNAVAILABLE)
        cart=self.get_cart(request)
        customer={k:values[k] for k in ['customer_name','email','phone','address_line1','address_line2','city','state','postal_code','country'] if k in values}
        order=build_order(cart=cart,customer=customer,payment_method='cod',user=request.user if request.user.is_authenticated else None,customer_note=values.get('customer_note',''))
        return Response({'order':OrderSerializer(order).data,'message':'Order placed. Cash on Delivery collection is due.'},status=status.HTTP_201_CREATED)

class WishlistView(APIView):
    from rest_framework.permissions import IsAuthenticated
    permission_classes=[IsAuthenticated]
    def get(self,request):
        return Response(WishlistSerializer(WishlistItem.objects.filter(user=request.user).select_related('product').prefetch_related('product__images'),many=True).data)
    def post(self,request):
        data=CartItemInputSerializer(data=request.data); data.is_valid(raise_exception=True)
        product=CommerceProduct.objects.filter(pk=data.validated_data['product_id'],status='published').first()
        if not product: raise ValidationError({'product_id':'Published product not found.'})
        item,_=WishlistItem.objects.get_or_create(user=request.user,product=product)
        return Response(WishlistSerializer(item).data,status=201)
    def delete(self,request):
        product_id=request.data.get('product_id')
        if not product_id: raise ValidationError({'product_id':'This field is required.'})
        WishlistItem.objects.filter(user=request.user,product_id=product_id).delete()
        return Response(status=204)

class ProductCompareView(APIView):
    permission_classes=[AllowAny]
    def get(self,request):
        raw=request.query_params.get('ids','')
        try: ids=[int(v) for v in raw.split(',') if v][:4]
        except ValueError: raise ValidationError({'ids':'Use comma-separated product IDs.'})
        if len(ids)<2: raise ValidationError({'ids':'Compare at least two products (maximum four).'} )
        products=CommerceProduct.objects.filter(id__in=ids,status='published').select_related('brand','category').prefetch_related('specifications','images')
        if products.count()!=len(set(ids)): raise ValidationError({'ids':'One or more products are unavailable.'})
        return Response(CommerceProductSerializer(products,many=True).data)


class ProductImportView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request, batch_id=None):
        if batch_id:
            batch = ProductImportBatch.objects.get(pk=batch_id)
            return Response({'id': batch.id, 'filename': batch.original_filename, 'status': batch.status, 'total_rows': batch.total_rows, 'valid_rows': batch.valid_rows, 'invalid_rows': batch.invalid_rows, 'errors': batch.error_report})
        return Response([{'id': b.id, 'filename': b.original_filename, 'status': b.status, 'total_rows': b.total_rows, 'valid_rows': b.valid_rows, 'invalid_rows': b.invalid_rows, 'created_at': b.created_at} for b in ProductImportBatch.objects.all()[:100]])

    def post(self, request, batch_id=None):
        if batch_id is None:
            upload = request.FILES.get('file')
            if not upload: raise ValidationError({'file': 'Upload a CSV file.'})
            if not upload.name.lower().endswith('.csv'): raise ValidationError({'file': 'Only CSV files are supported in this import version.'})
            if upload.size > 5 * 1024 * 1024: raise ValidationError({'file': 'Maximum file size is 5 MB.'})
            try:
                content = upload.read().decode('utf-8-sig')
                reader = csv.DictReader(io.StringIO(content))
                required = {'sku', 'name'}
                headers = set(reader.fieldnames or [])
                if not required.issubset(headers): raise ValidationError({'headers': 'CSV must include sku and name columns.'})
                staged, errors, seen = [], [], set()
                for line, raw in enumerate(reader, start=2):
                    row = {str(k).strip(): (v or '').strip() for k, v in raw.items() if k}
                    issue = []
                    sku, name = row.get('sku', ''), row.get('name', '')
                    if not sku or len(sku) > 64: issue.append('SKU is required and must be at most 64 characters.')
                    if not name or len(name) > 180: issue.append('Name is required and must be at most 180 characters.')
                    if sku in seen: issue.append('Duplicate SKU in this file.')
                    seen.add(sku)
                    for field in ('mrp', 'selling_price', 'gst_rate'):
                        if row.get(field):
                            try:
                                value = Decimal(row[field])
                                if not value.is_finite() or value < 0 or (field == 'gst_rate' and value > 100): issue.append(f'{field} is outside the allowed range.')
                            except InvalidOperation: issue.append(f'{field} must be a valid number.')
                    if row.get('price_mode') and row['price_mode'] not in ('public', 'quote'): issue.append('price_mode must be public or quote.')
                    if row.get('stock_quantity'):
                        try:
                            if int(row['stock_quantity']) < 0: issue.append('stock_quantity cannot be negative.')
                        except ValueError: issue.append('stock_quantity must be a whole number.')
                    if row.get('source_url') and not row['source_url'].startswith(('https://', 'http://')): issue.append('source_url must be an HTTP(S) URL.')
                    staged.append({'line': line, 'row': row, 'valid': not issue, 'errors': issue})
                    if issue: errors.append({'line': line, 'sku': sku, 'errors': issue})
                upload.seek(0)
                batch = ProductImportBatch.objects.create(file=upload, original_filename=upload.name, status='validated' if staged and not errors else 'uploaded', total_rows=len(staged), valid_rows=sum(1 for x in staged if x['valid']), invalid_rows=len(errors), staged_rows=staged, error_report=errors, created_by=request.user)
                return Response({'id': batch.id, 'status': batch.status, 'total_rows': batch.total_rows, 'valid_rows': batch.valid_rows, 'invalid_rows': batch.invalid_rows, 'errors': errors, 'message': 'Rows are staged only; no product has been published or changed.'}, status=201)
            except UnicodeDecodeError: raise ValidationError({'file': 'CSV must be UTF-8 encoded.'})
        batch = ProductImportBatch.objects.filter(pk=batch_id).first()
        if not batch: raise ValidationError({'batch': 'Import batch not found.'})
        if batch.status != 'validated' or batch.invalid_rows: raise ValidationError({'batch': 'Only a fully validated batch can be approved. Correct the CSV and upload again.'})
        with transaction.atomic():
            created = updated = 0
            for entry in batch.staged_rows:
                row = entry['row']
                brand = Brand.objects.filter(name__iexact=row.get('brand', '')).first() if row.get('brand') else None
                if row.get('brand') and not brand: brand = Brand.objects.create(name=row['brand'])
                category = ProductCategory.objects.filter(name__iexact=row.get('category', '')).first() if row.get('category') else None
                if row.get('category') and not category: category = ProductCategory.objects.create(name=row['category'])
                product = CommerceProduct.objects.filter(sku=row['sku']).first()
                old = None
                if product:
                    old = (product.mrp, product.selling_price, product.gst_rate)
                values = {'name': row['name'], 'brand': brand, 'category': category, 'model_number': row.get('model_number', ''), 'short_description': row.get('short_description', ''), 'description': row.get('description', ''), 'mrp': row.get('mrp') or None, 'selling_price': row.get('selling_price') or None, 'gst_rate': row.get('gst_rate') or '0', 'tax_inclusive': row.get('tax_inclusive', '').lower() in ('1', 'true', 'yes'), 'price_mode': row.get('price_mode') or 'public', 'stock_quantity': int(row.get('stock_quantity') or 0), 'track_inventory': row.get('track_inventory', '').lower() in ('1', 'true', 'yes'), 'status': 'draft'}
                if product:
                    for key, value in values.items(): setattr(product, key, value)
                    product.save(); updated += 1
                    new = (product.mrp, product.selling_price, product.gst_rate)
                    if old != new: ProductPriceAudit.objects.create(product=product, old_mrp=old[0], new_mrp=new[0], old_selling_price=old[1], new_selling_price=new[1], old_gst_rate=old[2], new_gst_rate=new[2], reason='Approved CSV import', actor=request.user)
                else:
                    product = CommerceProduct.objects.create(sku=row['sku'], created_by=request.user, **values); created += 1
                if row.get('source_url'):
                    ProductSource.objects.create(product=product, source_type='supplier', source_name='CSV import', source_url=row['source_url'], verification_status='unverified', notes='Imported source requires independent verification.')
            batch.status='approved'; batch.approved_by=request.user; batch.approved_at=timezone.now(); batch.save(update_fields=['status','approved_by','approved_at','updated_at'])
        return Response({'id': batch.id, 'status': batch.status, 'created': created, 'updated': updated, 'message': 'Products were imported as drafts. Review product data and publish individually after verification.'})

class ProductExportView(APIView):
    permission_classes = [IsAdminUser]
    def get(self, request):
        response = HttpResponse(content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = 'attachment; filename="shiva-products-export.csv"'
        response.write('\ufeff')
        fields = ['sku','name','brand','category','model_number','short_description','description','mrp','selling_price','gst_rate','tax_inclusive','price_mode','stock_quantity','track_inventory','status']
        writer = csv.DictWriter(response, fieldnames=fields); writer.writeheader()
        for p in CommerceProduct.objects.select_related('brand','category').order_by('sku'):
            writer.writerow({'sku':p.sku,'name':p.name,'brand':p.brand.name if p.brand else '', 'category':p.category.name if p.category else '', 'model_number':p.model_number,'short_description':p.short_description,'description':p.description,'mrp':p.mrp or '', 'selling_price':p.selling_price or '', 'gst_rate':p.gst_rate,'tax_inclusive':p.tax_inclusive,'price_mode':p.price_mode,'stock_quantity':p.stock_quantity,'track_inventory':p.track_inventory,'status':p.status})
        return response
