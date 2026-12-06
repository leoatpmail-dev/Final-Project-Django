from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from django.views.decorators.cache import cache_page
from django.views.decorators.vary import vary_on_cookie
from .cart import Cart
from .forms import CheckoutForm, ProfileForm, RegistrationForm, UserProfileForm
from .models import Category, Order, OrderItem, Product, ShippingAddress


class AccountLoginView(LoginView):
    template_name = 'login.html'
    redirect_authenticated_user = True
    extra_context = {'breadcrumbs': [('Вхід', None)]}


def home(request):
    return render(request, 'home.html')


def product_list(request):
    search = request.GET.get('q', '').strip()
    category = request.GET.get('category', '').strip()
    platform = request.GET.get('platform', '').strip()
    min_price = request.GET.get('min_price', '').strip()
    max_price = request.GET.get('max_price', '').strip()
    parsed = {}
    filters_are_valid = True
    for field, value in (('min_price', min_price), ('max_price', max_price)):
        if value:
            try:
                price = Decimal(value)
                if not price.is_finite() or price < 0:
                    raise InvalidOperation
                parsed[field] = price
            except (InvalidOperation, ValueError):
                filters_are_valid = False
                messages.error(request, 'Вкажіть коректну невід’ємну ціну.')
    sort = request.GET.get('sort', 'name')
    options = {
        'name': 'name',
        'price_asc': 'price',
        'price_desc': '-price',
        'newest': '-created_at',
    }
    sort = sort if sort in options else 'name'
    products = Product.objects.filter(
        is_active=True,
        category__is_active=True,
    ).select_related('category')
    if search:
        products = products.filter(
            Q(name__icontains=search)
            | Q(description__icontains=search)
            | Q(category__name__icontains=search)
            | Q(platform__icontains=search)
        )
    if category:
        products = products.filter(category__slug=category)
    if platform:
        products = products.filter(platform__iexact=platform)
    if 'min_price' in parsed:
        products = products.filter(price__gte=parsed['min_price'])
    if 'max_price' in parsed:
        products = products.filter(price__lte=parsed['max_price'])
    page_obj = Paginator(
        products.order_by(options[sort]),
        12,
    ).get_page(request.GET.get('page'))
    categories = Category.objects.filter(is_active=True)
    platforms = (
        Product.objects.filter(is_active=True)
        .exclude(platform='')
        .values_list('platform', flat=True)
        .distinct()
        .order_by('platform')
    )

    return render(request, 'all_products.html', {
        'page_obj': page_obj,
        'categories': categories,
        'platforms': platforms,
        'filters': {
            'q': search,
            'category': category,
            'platform': platform,
            'min_price': min_price,
            'max_price': max_price,
            'sort': sort,
        },
        'breadcrumbs': [('Каталог', None)],
    })


def product_detail(request, slug):
    product = get_object_or_404(
        Product.objects.filter(is_active=True).select_related('category'),
        slug=slug,
    )
    return render(request, 'detailed_product.html', {
        'product': product,
        'breadcrumbs': [('Каталог', 'shop:product_list'), (product.name, None)],
    })


def cart_detail(request):
    return render(request, 'cart.html', {
        'cart': Cart(request),
        'breadcrumbs': [('Кошик', None)],
    })


def checkout(request):
    cart = Cart(request)
    cart_items = cart.items
    if not cart_items:
        messages.error(request, 'Ваш кошик порожній.')
        return redirect('shop:cart_detail')

    total_price = cart.get_total_price()
    form = CheckoutForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            order = Order.objects.create(
                user=request.user if request.user.is_authenticated else None,
                total_price=total_price,
            )
            ShippingAddress.objects.create(order=order, **form.cleaned_data)
            OrderItem.objects.bulk_create([
                OrderItem(
                    order=order,
                    product=item['product'],
                    quantity=item['quantity'],
                    price=item['product'].price,
                )
                for item in cart_items
            ])
        cart.clear()
        messages.success(request, 'Замовлення оформлено.')
        return redirect('shop:order_complete')

    return render(request, 'checkout.html', {
        'form': form,
        'cart': cart,
        'cart_items': cart_items,
        'total_price': total_price,
        'breadcrumbs': [('Кошик', 'shop:cart_detail'), ('Оформлення замовлення', None)],
    })


def order_complete(request):
    return render(request, 'order_complete.html', {
        'breadcrumbs': [('Замовлення оформлено', None)],
    })


@require_POST
def cart_add(request, product_id):
    product = get_object_or_404(
        Product,
        pk=product_id,
        is_active=True,
        category__is_active=True,
    )
    try:
        quantity = int(request.POST.get('quantity', '1'))
    except (TypeError, ValueError):
        quantity = 1
    if not 1 <= quantity <= 99:
        messages.error(request, 'Кількість має бути від 1 до 99.')
        return redirect('shop:product_detail', slug=product.slug)
    if not Cart(request).add(product, quantity):
        messages.error(request, 'У кошику не може бути більше 99 одиниць цього товару.')
        return redirect('shop:product_detail', slug=product.slug)
    messages.success(request, f'«{product.name}» додано до кошика.')
    return redirect('shop:cart_detail')


@require_POST
def cart_remove(request, product_id):
    Cart(request).remove(product_id)
    messages.success(request, 'Товар видалено з кошика.')
    return redirect('shop:cart_detail')


def register(request):
    if request.user.is_authenticated:
        return redirect('shop:profile')
    form = RegistrationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, 'Акаунт створено. Вітаємо в магазині!')
        return redirect('shop:profile')
    return render(request, 'register.html', {
        'form': form,
        'breadcrumbs': [('Реєстрація', None)],
    })


@login_required
@vary_on_cookie
@cache_page(60 * 5)
def profile(request):
    return render(request, 'profile.html', {
        'profile': request.user.profile,
        'breadcrumbs': [('Мій профіль', None)],
    })


@login_required
def edit_profile(request):
    user_form = ProfileForm(request.POST or None, instance=request.user)
    profile_form = UserProfileForm(
        request.POST or None,
        request.FILES or None,
        instance=request.user.profile,
    )
    if request.method == 'POST' and user_form.is_valid() and profile_form.is_valid():
        user_form.save()
        profile_form.save()
        messages.success(request, 'Профіль оновлено.')
        return redirect('shop:profile')
    return render(request, 'edit_profile.html', {
        'user_form': user_form,
        'profile_form': profile_form,
        'breadcrumbs': [
            ('Мій профіль', 'shop:profile'),
            ('Редагування профілю', None),
        ],
    })
