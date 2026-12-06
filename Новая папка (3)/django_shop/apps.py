from django.apps import AppConfig


class DjangoShopConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'django_shop'
    label = 'accounts'
    verbose_name = 'Крамниця ігор'

    def ready(self):
        import django_shop.signals
