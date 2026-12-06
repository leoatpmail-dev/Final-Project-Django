from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator, MinValueValidator
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.text import slugify


def validate_image_size(image):
    if image.size > 5 * 1024 * 1024:
        raise ValidationError('Розмір зображення не має перевищувати 5 МБ.')


class CustomUser(AbstractUser):
    class Meta:
        verbose_name = 'користувач'
        verbose_name_plural = 'користувачі'


class UserProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='profile',
        verbose_name='Користувач',
    )
    profile_picture = models.ImageField(
        'Profile Picture',
        upload_to='profile_pics/',
        null=True,
        blank=True,
    )
    phone = models.CharField('Телефон', max_length=13, null=True, blank=True)
    birth_date = models.DateField('Дата народження', blank=True, null=True)
    bio = models.CharField(
        'Про себе',
        max_length=1000,
        default='No biography has been written',
    )

    class Meta:
        verbose_name = 'профіль користувача'
        verbose_name_plural = 'профілі користувачів'

    def __str__(self):
        return f'Профіль {self.user.username}'


class Category(models.Model):
    name = models.CharField('Назва', max_length=100)
    slug = models.SlugField('URL', max_length=120, unique=True, blank=True)
    description = models.TextField('Опис', blank=True)
    is_active = models.BooleanField('Активна', default=True)

    class Meta:
        db_table = 'shop_category'
        ordering = ['name']

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name, allow_unicode=True)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Product(models.Model):
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name='products',
        verbose_name='Категорія',
    )
    name = models.CharField('Назва', max_length=200)
    slug = models.SlugField('URL', max_length=220, unique=True, blank=True)
    description = models.TextField('Опис')
    price = models.DecimalField(
        'Ціна',
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0)],
    )
    main_image = models.ImageField(
        'Основне зображення',
        upload_to='products/%Y/%m/%d/',
        blank=True,
        validators=[
            FileExtensionValidator(['jpg', 'jpeg', 'png', 'webp']),
            validate_image_size,
        ],
    )
    platform = models.CharField('Платформа', max_length=50, blank=True)
    is_active = models.BooleanField('Опубліковано', default=True)
    created_at = models.DateTimeField('Створено', auto_now_add=True)

    class Meta:
        db_table = 'shop_product'
        ordering = ['name']

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name, allow_unicode=True)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Order(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='orders',
        verbose_name='Користувач',
    )
    created_at = models.DateTimeField('Час замовлення', auto_now_add=True)
    is_paid = models.BooleanField('Статус оплати', default=False)
    total_price = models.DecimalField('Загальна сума', max_digits=12, decimal_places=2)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'замовлення'
        verbose_name_plural = 'замовлення'

    def __str__(self):
        return f'Замовлення #{self.pk}'


class OrderItem(models.Model):
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name='items',
        verbose_name='Замовлення',
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='order_items',
        verbose_name='Товар',
    )
    quantity = models.PositiveIntegerField('Кількість товару')
    price = models.DecimalField('Ціна за одиницю', max_digits=12, decimal_places=2)

    def __str__(self):
        return f'{self.product.name} - {self.quantity}'


class ShippingAddress(models.Model):
    order = models.OneToOneField(
        Order,
        on_delete=models.CASCADE,
        related_name='shipping_address',
        verbose_name='Замовлення',
    )
    name = models.CharField("Ім'я отримувача", max_length=50)
    city = models.CharField('Місто', max_length=100)
    address = models.CharField('Адреса', max_length=200)
    postal_code = models.CharField('Поштовий індекс', max_length=50)

    def __str__(self):
        return f'{self.name} — {self.city}'
