from decimal import Decimal, ROUND_HALF_UP
from django.db import transaction
from django.utils.crypto import get_random_string
from rest_framework.exceptions import ValidationError
from .models import ShoppingCart, CommerceOrder, CommerceOrderItem, CommerceProduct

CENT = Decimal('0.01')
def money(value): return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)

def build_order(*, cart, customer, payment_method, user=None, customer_note=''):
    if payment_method not in ('cod', 'razorpay'):
        raise ValidationError({'payment_method': 'Choose Razorpay or Cash on Delivery.'})
    with transaction.atomic():
        locked_cart = ShoppingCart.objects.select_for_update().get(pk=cart.pk, is_active=True)
        items = list(locked_cart.items.select_related('product').all())
        if not items: raise ValidationError({'cart': 'Your cart is empty.'})
        subtotal = Decimal('0.00'); tax_total = Decimal('0.00'); prepared = []
        for row in items:
            product = CommerceProduct.objects.select_for_update().get(pk=row.product_id)
            if product.status != 'published' or product.price_mode != 'public' or product.selling_price is None:
                raise ValidationError({'product': f'{product.name} is not currently available for online purchase.'})
            if row.quantity < product.minimum_order_quantity: raise ValidationError({'quantity': f'{product.name} minimum order quantity is {product.minimum_order_quantity}.'})
            if product.track_inventory and product.stock_quantity < row.quantity: raise ValidationError({'stock': f'Insufficient stock for {product.name}.'})
            unit = money(product.selling_price); line_subtotal = money(unit * row.quantity)
            tax = money(line_subtotal * product.gst_rate / (Decimal('100') + product.gst_rate)) if product.tax_inclusive and product.gst_rate else (Decimal('0.00') if product.tax_inclusive else money(line_subtotal * product.gst_rate / Decimal('100')))
            line_total = line_subtotal if product.tax_inclusive else money(line_subtotal + tax)
            subtotal += line_subtotal; tax_total += tax; prepared.append((product, row.quantity, unit, tax, line_total))
        subtotal, tax_total = money(subtotal), money(tax_total)
        order = CommerceOrder.objects.create(order_number='SHV' + get_random_string(10, allowed_chars='ABCDEFGHJKLMNPQRSTUVWXYZ23456789'), user=user, customer_name=customer['customer_name'], email=customer.get('email', ''), phone=customer['phone'], address_line1=customer['address_line1'], address_line2=customer.get('address_line2', ''), city=customer['city'], state=customer['state'], postal_code=customer['postal_code'], country=customer.get('country', 'India'), payment_method=payment_method, payment_status='cod_due' if payment_method == 'cod' else 'pending', subtotal=subtotal, tax_total=tax_total, shipping_total=Decimal('0.00'), grand_total=money(sum((x[4] for x in prepared), Decimal('0.00'))), customer_note=customer_note)
        for product, quantity, unit, tax, line_total in prepared:
            CommerceOrderItem.objects.create(order=order, product=product, sku_snapshot=product.sku, name_snapshot=product.name, model_snapshot=product.model_number, quantity=quantity, unit_price=unit, gst_rate=product.gst_rate, tax_amount=tax, line_total=line_total)
            if product.track_inventory:
                product.stock_quantity -= quantity; product.save(update_fields=['stock_quantity', 'updated_at'])
        locked_cart.is_active = False; locked_cart.save(update_fields=['is_active', 'updated_at'])
        return order
