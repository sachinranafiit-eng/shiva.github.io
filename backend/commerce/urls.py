from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import PublicBrandViewSet, PublicCategoryViewSet, PublicProductViewSet, CreateInquiryView, AdminInquiryViewSet, CartView, CartItemView, CheckoutView, WishlistView, ProductCompareView, ProductImportView, ProductExportView

router = DefaultRouter()
router.register('brands', PublicBrandViewSet, basename='commerce-brands')
router.register('categories', PublicCategoryViewSet, basename='commerce-categories')
router.register('products', PublicProductViewSet, basename='commerce-products')
admin_router = DefaultRouter()
admin_router.register('inquiries', AdminInquiryViewSet, basename='commerce-admin-inquiries')

urlpatterns = [path('admin/imports/', ProductImportView.as_view(), name='commerce-admin-imports'), path('admin/imports/<int:batch_id>/', ProductImportView.as_view(), name='commerce-admin-import-approve'), path('admin/export/', ProductExportView.as_view(), name='commerce-admin-export'), path('cart/', CartView.as_view(), name='commerce-cart'), path('cart/items/<int:item_id>/', CartItemView.as_view(), name='commerce-cart-item'), path('checkout/', CheckoutView.as_view(), name='commerce-checkout'), path('wishlist/', WishlistView.as_view(), name='commerce-wishlist'), path('compare/', ProductCompareView.as_view(), name='commerce-compare'), path('inquiries/', CreateInquiryView.as_view(), name='commerce-inquiry-create'), path('admin/', include(admin_router.urls)), path('', include(router.urls))]
