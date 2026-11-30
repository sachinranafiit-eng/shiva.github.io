from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import PublicBrandViewSet, PublicCategoryViewSet, PublicProductViewSet, CreateInquiryView, AdminInquiryViewSet

router = DefaultRouter()
router.register('brands', PublicBrandViewSet, basename='commerce-brands')
router.register('categories', PublicCategoryViewSet, basename='commerce-categories')
router.register('products', PublicProductViewSet, basename='commerce-products')
admin_router = DefaultRouter()
admin_router.register('inquiries', AdminInquiryViewSet, basename='commerce-admin-inquiries')

urlpatterns = [path('inquiries/', CreateInquiryView.as_view(), name='commerce-inquiry-create'), path('admin/', include(admin_router.urls)), path('', include(router.urls))]
