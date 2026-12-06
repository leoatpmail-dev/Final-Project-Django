from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.http import HttpResponse
from django.test import Client, TestCase
from django.urls import reverse

from .models import Category, Order, Product, UserProfile


class StoreAndCartTests(TestCase):
    def tearDown(self):
        cache.clear()

    def setUp(self):
        category = Category.objects.create(name='Пригоди')
        self.product = Product.objects.create(
            category=category,
            name='Тестова гра',
            description='Опис',
            price=Decimal('499.00'),
        )

    def test_catalog_and_detail(self):
        self.assertEqual(self.client.get(reverse('shop:product_list')).status_code, 200)
        self.assertEqual(
            self.client.get(
                reverse('shop:product_detail', args=[self.product.slug])
            ).status_code,
            200,
        )

    def test_catalog_filters_and_sorts_products(self):
        action_category = Category.objects.create(name='Екшн')
        more_expensive = Product.objects.create(
            category=action_category,
            name='Загадка',
            description='Особлива пригода',
            price=Decimal('900.00'),
            platform='PC',
        )
        catalog_url = reverse('shop:product_list')

        descending = self.client.get(catalog_url, {'sort': 'price_desc'})
        ascending = self.client.get(catalog_url, {'sort': 'price_asc'})
        filtered = self.client.get(
            catalog_url,
            {
                'q': 'Загадка',
                'category': action_category.slug,
                'platform': 'PC',
                'min_price': '800',
                'max_price': '1000',
            },
        )

        self.assertEqual(
            list(descending.context['page_obj'].object_list),
            [more_expensive, self.product],
        )
        self.assertEqual(
            list(ascending.context['page_obj'].object_list),
            [self.product, more_expensive],
        )
        self.assertEqual(
            list(filtered.context['page_obj'].object_list),
            [more_expensive],
        )

    def test_catalog_shows_image_added_after_initial_request(self):
        catalog_url = reverse('shop:product_list')
        self.client.get(catalog_url)

        self.product.main_image = 'products/catalog-cover.jpg'
        self.product.save(update_fields=['main_image'])
        response = self.client.get(catalog_url)

        self.assertContains(response, 'src="/media/products/catalog-cover.jpg"')

    def test_home_page_links_to_catalog_cart_and_account_pages(self):
        response = self.client.get(reverse('shop:home'))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'home.html')
        for route_name in ('product_list', 'cart_detail', 'login', 'register'):
            self.assertContains(response, reverse(f'shop:{route_name}'))

    def test_cart_add_remove(self):
        response = self.client.post(
            reverse('shop:cart_add', args=[self.product.pk]),
            {'quantity': '2'},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.session['cart'][str(self.product.pk)], 2)
        response = self.client.post(
            reverse('shop:cart_remove', args=[self.product.pk])
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.session['cart'], {})

    def test_checkout_creates_order_and_shipping_address(self):
        self.client.post(
            reverse('shop:cart_add', args=[self.product.pk]),
            {'quantity': '2'},
        )
        response = self.client.post(reverse('shop:checkout'), {
            'name': 'Олена',
            'city': 'Київ',
            'address': 'вул. Хрещатик, 1',
            'postal_code': '01001',
        })

        self.assertRedirects(response, reverse('shop:order_complete'))
        order = Order.objects.get()
        self.assertEqual(order.total_price, Decimal('998.00'))
        self.assertEqual(order.items.get().quantity, 2)
        self.assertEqual(order.items.get().price, Decimal('499.00'))
        self.assertEqual(order.shipping_address.name, 'Олена')
        self.assertEqual(order.shipping_address.city, 'Київ')
        self.assertFalse(self.client.session.get('cart'))
        confirmation = self.client.get(reverse('shop:order_complete'))
        self.assertEqual(confirmation.status_code, 200)
        self.assertTemplateUsed(confirmation, 'order_complete.html')
        self.assertContains(confirmation, 'Замовлення оформлено')
        self.assertContains(confirmation, 'Дякуємо за покупку')

    def test_checkout_passes_session_cart_items_and_total_to_template(self):
        self.client.post(
            reverse('shop:cart_add', args=[self.product.pk]),
            {'quantity': '2'},
        )

        with patch('django_shop.views.render', return_value=HttpResponse()) as render:
            response = self.client.get(reverse('shop:checkout'))

        self.assertEqual(response.status_code, 200)
        template_name = render.call_args.args[1]
        context = render.call_args.args[2]
        self.assertEqual(template_name, 'checkout.html')
        self.assertEqual(context['cart_items'][0]['product'], self.product)
        self.assertEqual(context['cart_items'][0]['quantity'], 2)
        self.assertEqual(context['cart_items'][0]['total_price'], Decimal('998.00'))
        self.assertEqual(context['total_price'], Decimal('998.00'))
        self.assertIn('form', context)

    def test_registration_creates_profile(self):
        response = self.client.post(reverse('shop:register'), {
            'username': 'gamer',
            'first_name': 'Олена',
            'last_name': 'Гравець',
            'email': 'gamer@example.com',
            'password1': 'Safe-password-123!',
            'password2': 'Safe-password-123!',
        })
        self.assertEqual(response.status_code, 302)
        user = get_user_model().objects.get(username='gamer')
        self.assertTrue(UserProfile.objects.filter(user=user).exists())

    def test_catalog_cache_is_invalidated_after_product_change(self):
        first = self.client.get(reverse('shop:product_list'))
        self.assertContains(first, 'Тестова гра')

        self.product.name = 'Оновлена гра'
        self.product.save()
        cache.clear()

        updated = self.client.get(reverse('shop:product_list'))
        self.assertContains(updated, 'Оновлена гра')
        self.assertNotContains(updated, 'Тестова гра')

    def test_profile_cache_is_invalidated_after_profile_change(self):
        user = get_user_model().objects.create_user(
            username='cached-user',
            password='Safe-password-123!',
            email='old@example.com',
        )
        self.client.force_login(user)

        first = self.client.get(reverse('shop:profile'))
        self.assertContains(first, 'old@example.com')

        user.email = 'new@example.com'
        user.save()
        cache.clear()
        updated = self.client.get(reverse('shop:profile'))
        self.assertContains(updated, 'new@example.com')
        self.assertNotContains(updated, 'old@example.com')

    def test_post_requests_require_csrf_token(self):
        csrf_client = Client(enforce_csrf_checks=True)
        response = csrf_client.post(
            reverse('shop:cart_add', args=[self.product.pk]),
            {'quantity': '1'},
        )
        self.assertEqual(response.status_code, 403)

    def test_checkout_rejects_empty_required_fields(self):
        self.client.post(
            reverse('shop:cart_add', args=[self.product.pk]),
            {'quantity': '1'},
        )
        response = self.client.post(reverse('shop:checkout'), {})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Це поле обов’язкове')
        self.assertFalse(Order.objects.exists())
