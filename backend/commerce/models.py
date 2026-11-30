from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.utils.text import slugify


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Brand(TimeStampedModel):
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    description = models.TextField(blank=True)
    logo = models.ImageField(upload_to='commerce/brands/', blank=True)
    website = models.URLField(blank=True)
    active = models.BooleanField(default=True)
    display_order = models.PositiveIntegerField(default=0)
    authorization_note = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ['display_order', 'name']

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class ProductCategory(TimeStampedModel):
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    parent = models.ForeignKey('self', null=True, blank=True, on_delete=models.PROTECT, related_name='children')
    description = models.TextField(blank=True)
    image = models.ImageField(upload_to='commerce/categories/', blank=True)
    active = models.BooleanField(default=True)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name_plural = 'Product categories'
        ordering = ['display_order', 'name']

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class CommerceProduct(TimeStampedModel):
    STATUS_CHOICES = [('draft', 'Draft'), ('review', 'Needs review'), ('published', 'Published'), ('inactive', 'Inactive'), ('archived', 'Archived')]
    PRICE_CHOICES = [('public', 'Public price'), ('quote', 'Price on request')]
    sku = models.CharField(max_length=64, unique=True)
    slug = models.SlugField(max_length=180, unique=True, blank=True)
    name = models.CharField(max_length=180)
    model_number = models.CharField(max_length=120, blank=True, db_index=True)
    brand = models.ForeignKey(Brand, null=True, blank=True, on_delete=models.PROTECT, related_name='products')
    category = models.ForeignKey(ProductCategory, null=True, blank=True, on_delete=models.PROTECT, related_name='products')
    short_description = models.CharField(max_length=500, blank=True)
    description = models.TextField(blank=True)
    warranty_text = models.CharField(max_length=180, blank=True)
    country_of_origin = models.CharField(max_length=80, blank=True)
    mrp = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(Decimal('0'))])
    selling_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(Decimal('0'))])
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0'), validators=[MinValueValidator(Decimal('0')), MaxValueValidator(Decimal('100'))])
    tax_inclusive = models.BooleanField(default=False)
    price_mode = models.CharField(max_length=10, choices=PRICE_CHOICES, default='public')
    stock_quantity = models.PositiveIntegerField(default=0)
    track_inventory = models.BooleanField(default=False)
    minimum_order_quantity = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    weight_kg = models.DecimalField(max_digits=9, decimal_places=3, null=True, blank=True, validators=[MinValueValidator(Decimal('0'))])
    dimensions = models.CharField(max_length=120, blank=True)
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default='draft', db_index=True)
    featured = models.BooleanField(default=False)
    seo_title = models.CharField(max_length=180, blank=True)
    seo_description = models.CharField(max_length=320, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='commerce_products_created')

    class Meta:
        ordering = ['name']
        constraints = [models.CheckConstraint(condition=models.Q(stock_quantity__gte=0), name='commerce_product_stock_nonnegative')]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(f'{self.name}-{self.model_number or self.sku}')[:180]
        super().save(*args, **kwargs)

    @property
    def available_stock(self):
        return self.stock_quantity if self.track_inventory else None

    def __str__(self):
        return f'{self.name} ({self.sku})'


class ProductImage(TimeStampedModel):
    product = models.ForeignKey(CommerceProduct, on_delete=models.CASCADE, related_name='images')
    image = models.ImageField(upload_to='commerce/products/')
    alt_text = models.CharField(max_length=180, blank=True)
    source_url = models.URLField(blank=True)
    rights_note = models.CharField(max_length=255, blank=True)
    is_primary = models.BooleanField(default=False)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['sort_order', 'id']
        constraints = [models.UniqueConstraint(fields=['product'], condition=models.Q(is_primary=True), name='commerce_one_primary_image')]

    def __str__(self):
        return f'Image for {self.product.sku}'


class ProductSpecification(TimeStampedModel):
    product = models.ForeignKey(CommerceProduct, on_delete=models.CASCADE, related_name='specifications')
    group = models.CharField(max_length=100, blank=True)
    key = models.CharField(max_length=120)
    value = models.CharField(max_length=500)
    unit = models.CharField(max_length=40, blank=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['group', 'sort_order', 'key']

    def __str__(self):
        return f'{self.product.sku}: {self.key}'


class ProductDocument(TimeStampedModel):
    DOCUMENT_TYPES = [('datasheet', 'Datasheet'), ('manual', 'User manual'), ('installation', 'Installation guide'), ('warranty', 'Warranty'), ('other', 'Other')]
    product = models.ForeignKey(CommerceProduct, on_delete=models.CASCADE, related_name='documents')
    title = models.CharField(max_length=180)
    document_type = models.CharField(max_length=16, choices=DOCUMENT_TYPES, default='datasheet')
    file = models.FileField(upload_to='commerce/documents/')
    source_url = models.URLField(blank=True)
    verified = models.BooleanField(default=False)

    def __str__(self):
        return f'{self.product.sku}: {self.title}'


class ProductPriceAudit(models.Model):
    product = models.ForeignKey(CommerceProduct, on_delete=models.PROTECT, related_name='price_audits')
    old_mrp = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    new_mrp = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    old_selling_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    new_selling_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    old_gst_rate = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    new_gst_rate = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    reason = models.CharField(max_length=255, blank=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']


class ProductSource(TimeStampedModel):
    SOURCE_TYPES = [('manufacturer', 'Manufacturer'), ('distributor', 'Authorized distributor'), ('supplier', 'Supplier upload'), ('manual', 'Manual entry')]
    VERIFICATION_STATES = [('unverified', 'Unverified'), ('verified', 'Verified'), ('rejected', 'Rejected')]
    product = models.ForeignKey(CommerceProduct, on_delete=models.CASCADE, related_name='sources')
    source_type = models.CharField(max_length=16, choices=SOURCE_TYPES, default='manual')
    source_name = models.CharField(max_length=180, blank=True)
    source_url = models.URLField(blank=True)
    captured_at = models.DateTimeField(null=True, blank=True)
    verification_status = models.CharField(max_length=12, choices=VERIFICATION_STATES, default='unverified')
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    def __str__(self):
        return f'{self.product.sku}: {self.source_name or self.source_type}'


class Inquiry(TimeStampedModel):
    STATUS_CHOICES = [('new', 'New'), ('contacted', 'Contacted'), ('quoted', 'Quoted'), ('converted', 'Converted'), ('closed', 'Closed')]
    customer_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=20)
    email = models.EmailField(blank=True)
    product = models.ForeignKey(CommerceProduct, null=True, blank=True, on_delete=models.SET_NULL, related_name='inquiries')
    product_name_snapshot = models.CharField(max_length=180, blank=True)
    model_snapshot = models.CharField(max_length=120, blank=True)
    quantity = models.PositiveIntegerField(default=1)
    message = models.TextField(blank=True)
    source_page = models.URLField(blank=True)
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default='new', db_index=True)
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.customer_name} - {self.product_name_snapshot or "General inquiry"}'


class ShoppingCart(TimeStampedModel):
    """Cart can belong to a signed-in customer or a browser-held random token."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE, related_name='commerce_carts')
    guest_token = models.UUIDField(null=True, blank=True, unique=True, db_index=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f'Cart {self.pk}'


class CartItem(TimeStampedModel):
    cart = models.ForeignKey(ShoppingCart, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(CommerceProduct, on_delete=models.PROTECT, related_name='cart_items')
    quantity = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])

    class Meta:
        constraints = [models.UniqueConstraint(fields=['cart', 'product'], name='commerce_cart_product_unique')]


class WishlistItem(TimeStampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='commerce_wishlist')
    product = models.ForeignKey(CommerceProduct, on_delete=models.CASCADE, related_name='wishlisted_by')

    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'product'], name='commerce_wishlist_product_unique')]


class CommerceOrder(TimeStampedModel):
    STATUS_CHOICES = [('pending', 'Pending'), ('confirmed', 'Confirmed'), ('processing', 'Processing'), ('shipped', 'Shipped'), ('delivered', 'Delivered'), ('cancelled', 'Cancelled'), ('refunded', 'Refunded')]
    PAYMENT_METHODS = [('razorpay', 'Razorpay'), ('cod', 'Cash on Delivery')]
    PAYMENT_STATES = [('pending', 'Pending'), ('paid', 'Paid'), ('failed', 'Failed'), ('cod_due', 'COD collection due'), ('refunded', 'Refunded')]
    order_number = models.CharField(max_length=32, unique=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='commerce_orders')
    customer_name = models.CharField(max_length=120)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=20)
    address_line1 = models.CharField(max_length=255)
    address_line2 = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    postal_code = models.CharField(max_length=12)
    country = models.CharField(max_length=80, default='India')
    payment_method = models.CharField(max_length=12, choices=PAYMENT_METHODS)
    payment_status = models.CharField(max_length=12, choices=PAYMENT_STATES, default='pending')
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default='pending')
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0'))
    tax_total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0'))
    shipping_total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0'))
    grand_total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0'))
    customer_note = models.TextField(blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.order_number


class CommerceOrderItem(models.Model):
    order = models.ForeignKey(CommerceOrder, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(CommerceProduct, null=True, blank=True, on_delete=models.SET_NULL)
    sku_snapshot = models.CharField(max_length=64)
    name_snapshot = models.CharField(max_length=180)
    model_snapshot = models.CharField(max_length=120, blank=True)
    quantity = models.PositiveIntegerField()
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2)
    tax_amount = models.DecimalField(max_digits=12, decimal_places=2)
    line_total = models.DecimalField(max_digits=12, decimal_places=2)


class CommercePayment(TimeStampedModel):
    order = models.ForeignKey(CommerceOrder, on_delete=models.PROTECT, related_name='payments')
    provider = models.CharField(max_length=20, default='razorpay')
    provider_order_id = models.CharField(max_length=120, blank=True, db_index=True)
    provider_payment_id = models.CharField(max_length=120, blank=True, db_index=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default='INR')
    status = models.CharField(max_length=16, default='created')
    signature_verified = models.BooleanField(default=False)
    idempotency_key = models.CharField(max_length=100, unique=True)
    raw_event = models.JSONField(default=dict, blank=True)

    def __str__(self):
        return f'{self.provider} {self.order.order_number}'


class ProductImportBatch(TimeStampedModel):
    STATUS_CHOICES = [('uploaded', 'Uploaded'), ('validated', 'Validated'), ('approved', 'Approved'), ('rejected', 'Rejected')]
    file = models.FileField(upload_to='commerce/imports/%Y/%m/')
    original_filename = models.CharField(max_length=255)
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default='uploaded', db_index=True)
    total_rows = models.PositiveIntegerField(default=0)
    valid_rows = models.PositiveIntegerField(default=0)
    invalid_rows = models.PositiveIntegerField(default=0)
    staged_rows = models.JSONField(default=list, blank=True)
    error_report = models.JSONField(default=list, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name='commerce_import_batches')
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='commerce_imports_approved')
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'Import {self.pk}: {self.original_filename} ({self.status})'
