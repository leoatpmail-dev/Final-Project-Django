from decimal import Decimal

from .models import Product


class Cart:
    session_key = 'cart'

    def __init__(self, request):
        self.session = request.session
        self.data = self.session.setdefault(self.session_key, {})

    def add(self, product, quantity=1):
        product_id = str(product.pk)
        new_quantity = self.data.get(product_id, 0) + quantity
        if new_quantity > 99:
            return False
        self.data[product_id] = new_quantity
        self.session.modified = True
        return True

    def remove(self, product_id):
        self.data.pop(str(product_id), None)
        self.session.modified = True

    def clear(self):
        self.session.pop(self.session_key, None)
        self.data = {}
        self.session.modified = True

    def __len__(self):
        return sum(self.data.values())

    @property
    def items(self):
        products = Product.objects.filter(
            pk__in=self.data.keys(),
            is_active=True,
            category__is_active=True,
        ).select_related('category')
        return [
            {
                'product': product,
                'quantity': self.data[str(product.pk)],
                'total_price': product.price * self.data[str(product.pk)],
            }
            for product in products
        ]

    def get_total_price(self):
        return sum(
            (item['total_price'] for item in self.items),
            Decimal('0.00'),
        )


def cart_context(request):
    return {'cart': Cart(request)}
