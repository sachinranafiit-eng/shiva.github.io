import re
from rest_framework import serializers
from .models import Brand, ProductCategory, CommerceProduct, ProductImage, ProductSpecification, ProductDocument, Inquiry

class BrandSerializer(serializers.ModelSerializer):
    class Meta:
        model = Brand
        fields = ['id', 'name', 'slug', 'description', 'logo', 'website']

class ProductCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductCategory
        fields = ['id', 'name', 'slug', 'parent', 'description', 'image']

class ProductImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductImage
        fields = ['id', 'image', 'alt_text', 'is_primary', 'sort_order']

class ProductSpecificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductSpecification
        fields = ['id', 'group', 'key', 'value', 'unit', 'sort_order']

class ProductDocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductDocument
        fields = ['id', 'title', 'document_type', 'file']

class CommerceProductSerializer(serializers.ModelSerializer):
    brand = BrandSerializer(read_only=True)
    category = ProductCategorySerializer(read_only=True)
    images = ProductImageSerializer(many=True, read_only=True)
    specifications = ProductSpecificationSerializer(many=True, read_only=True)
    documents = ProductDocumentSerializer(many=True, read_only=True)
    class Meta:
        model = CommerceProduct
        fields = ['id', 'sku', 'slug', 'name', 'model_number', 'brand', 'category', 'short_description', 'description', 'warranty_text', 'country_of_origin', 'mrp', 'selling_price', 'gst_rate', 'tax_inclusive', 'price_mode', 'stock_quantity', 'track_inventory', 'minimum_order_quantity', 'weight_kg', 'dimensions', 'featured', 'images', 'specifications', 'documents', 'created_at', 'updated_at']

class InquiryCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Inquiry
        fields = ['id', 'customer_name', 'phone', 'email', 'product', 'quantity', 'message', 'source_page', 'created_at']
        read_only_fields = ['id', 'created_at']
    def validate_phone(self, value):
        digits = re.sub(r'\D', '', value)
        if not 10 <= len(digits) <= 15:
            raise serializers.ValidationError('Enter a valid phone number.')
        return value.strip()
    def validate_product(self, value):
        if value and value.status != 'published':
            raise serializers.ValidationError('This product is not available for inquiry.')
        return value
    def create(self, validated_data):
        product = validated_data.get('product')
        if product:
            validated_data['product_name_snapshot'] = product.name
            validated_data['model_snapshot'] = product.model_number
        return super().create(validated_data)


from .models import ShoppingCart, CartItem, CommerceOrder, CommerceOrderItem, WishlistItem

class CartItemInputSerializer(serializers.Serializer):
    product_id = serializers.IntegerField(min_value=1)
    quantity = serializers.IntegerField(min_value=1, max_value=1000, default=1)

class CartQuantitySerializer(serializers.Serializer):
    quantity = serializers.IntegerField(min_value=1, max_value=1000)

class CheckoutSerializer(serializers.Serializer):
    customer_name = serializers.CharField(max_length=120)
    email = serializers.EmailField(required=False, allow_blank=True)
    phone = serializers.CharField(max_length=20)
    address_line1 = serializers.CharField(max_length=255)
    address_line2 = serializers.CharField(max_length=255, required=False, allow_blank=True)
    city = serializers.CharField(max_length=100)
    state = serializers.CharField(max_length=100)
    postal_code = serializers.RegexField(r'^\d{6}$', error_messages={'invalid': 'Enter a valid 6-digit Indian PIN code.'})
    country = serializers.CharField(max_length=80, default='India')
    payment_method = serializers.ChoiceField(choices=['cod', 'razorpay'])
    customer_note = serializers.CharField(required=False, allow_blank=True)
    def validate_phone(self, value):
        digits = re.sub(r'\D', '', value)
        if not 10 <= len(digits) <= 15: raise serializers.ValidationError('Enter a valid phone number.')
        return value.strip()

class OrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = CommerceOrderItem
        fields = ['sku_snapshot', 'name_snapshot', 'model_snapshot', 'quantity', 'unit_price', 'gst_rate', 'tax_amount', 'line_total']

class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    class Meta:
        model = CommerceOrder
        fields = ['order_number', 'customer_name', 'phone', 'payment_method', 'payment_status', 'status', 'subtotal', 'tax_total', 'shipping_total', 'grand_total', 'items', 'created_at']

class WishlistSerializer(serializers.ModelSerializer):
    product = CommerceProductSerializer(read_only=True)
    class Meta:
        model = WishlistItem
        fields = ['id', 'product', 'created_at']
, error_messages={'invalid': 'Enter a valid 6-digit Indian PIN code.'})
    country = serializers.CharField(max_length=80, default='India')
    payment_method = serializers.ChoiceField(choices=['cod', 'razorpay'])
    customer_note = serializers.CharField(required=False, allow_blank=True)
    def validate_phone(self, value):
        digits = re.sub(r'\\D', '', value)
        if not 10 <= len(digits) <= 15: raise serializers.ValidationError('Enter a valid phone number.')
        return value.strip()

class OrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = CommerceOrderItem
        fields = ['sku_snapshot', 'name_snapshot', 'model_snapshot', 'quantity', 'unit_price', 'gst_rate', 'tax_amount', 'line_total']

class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    class Meta:
        model = CommerceOrder
        fields = ['order_number', 'customer_name', 'phone', 'payment_method', 'payment_status', 'status', 'subtotal', 'tax_total', 'shipping_total', 'grand_total', 'items', 'created_at']

class WishlistSerializer(serializers.ModelSerializer):
    product = CommerceProductSerializer(read_only=True)
    class Meta:
        model = WishlistItem
        fields = ['id', 'product', 'created_at']
