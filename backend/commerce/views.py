from django.db.models import Q
from rest_framework import generics, viewsets, filters
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.throttling import AnonRateThrottle
from .models import Brand, ProductCategory, CommerceProduct, Inquiry
from .serializers import BrandSerializer, ProductCategorySerializer, CommerceProductSerializer, InquiryCreateSerializer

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
            qs = qs.filter(category__slug=params['category'])
        if params.get('brand'):
            qs = qs.filter(brand__slug=params['brand'])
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
