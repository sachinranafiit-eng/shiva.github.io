from django.contrib import admin
from .models import Brand, ProductCategory, CommerceProduct, ProductImage, ProductSpecification, ProductDocument, ProductPriceAudit, ProductSource, Inquiry

class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1

class ProductSpecificationInline(admin.TabularInline):
    model = ProductSpecification
    extra = 2

class ProductDocumentInline(admin.TabularInline):
    model = ProductDocument
    extra = 0

class ProductSourceInline(admin.TabularInline):
    model = ProductSource
    extra = 0
    readonly_fields = ('reviewed_by', 'reviewed_at')

@admin.register(CommerceProduct)
class CommerceProductAdmin(admin.ModelAdmin):
    list_display = ('sku', 'name', 'brand', 'category', 'selling_price', 'price_mode', 'status', 'stock_quantity', 'featured')
    list_filter = ('status', 'price_mode', 'brand', 'category', 'featured', 'tax_inclusive')
    search_fields = ('sku', 'name', 'model_number', 'brand__name')
    list_editable = ('selling_price', 'status', 'featured')
    prepopulated_fields = {'slug': ('name',)}
    inlines = [ProductImageInline, ProductSpecificationInline, ProductDocumentInline, ProductSourceInline]
    readonly_fields = ('created_at', 'updated_at')
    fieldsets = ((None, {'fields': ('sku', 'slug', 'name', 'model_number', 'brand', 'category', 'short_description', 'description')}), ('Public pricing and tax', {'fields': ('price_mode', 'mrp', 'selling_price', 'gst_rate', 'tax_inclusive')}), ('Inventory and shipping', {'fields': ('track_inventory', 'stock_quantity', 'minimum_order_quantity', 'weight_kg', 'dimensions')}), ('Product information', {'fields': ('warranty_text', 'country_of_origin', 'status', 'featured')}), ('SEO', {'fields': ('seo_title', 'seo_description')}), ('Audit', {'fields': ('created_by', 'created_at', 'updated_at')}))

@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    list_display = ('name', 'active', 'display_order')
    list_editable = ('active', 'display_order')
    search_fields = ('name',)
    prepopulated_fields = {'slug': ('name',)}

@admin.register(ProductCategory)
class ProductCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'parent', 'active', 'display_order')
    list_editable = ('active', 'display_order')
    list_filter = ('active',)
    search_fields = ('name',)
    prepopulated_fields = {'slug': ('name',)}

@admin.register(ProductPriceAudit)
class ProductPriceAuditAdmin(admin.ModelAdmin):
    list_display = ('product', 'old_selling_price', 'new_selling_price', 'actor', 'created_at')
    readonly_fields = tuple(f.name for f in ProductPriceAudit._meta.fields)
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False

@admin.register(ProductSource)
class ProductSourceAdmin(admin.ModelAdmin):
    list_display = ('product', 'source_type', 'source_name', 'verification_status', 'captured_at', 'reviewed_by')
    list_filter = ('source_type', 'verification_status')
    search_fields = ('product__sku', 'product__name', 'source_name')
    readonly_fields = ('reviewed_by', 'reviewed_at')

@admin.register(Inquiry)
class InquiryAdmin(admin.ModelAdmin):
    list_display = ('customer_name', 'phone', 'product_name_snapshot', 'quantity', 'status', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('customer_name', 'phone', 'email', 'product_name_snapshot')
    list_editable = ('status',)
    readonly_fields = ('created_at', 'updated_at', 'product_name_snapshot', 'model_snapshot')
