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
from .models import Brand, ProductCategory, CommerceProduct, Inquiry, ShoppingCart, CartItem, WishlistItem, CommerceOrder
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
