import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'django_shop.shop_project.settings')

application = get_wsgi_application()
