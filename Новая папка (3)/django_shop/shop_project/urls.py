from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.staticfiles.urls import staticfiles_urlpatterns
from django.urls import include, path

admin.site.site_header = 'Адміністрування ігрового магазину'
admin.site.site_title = 'Адміністрування ігрового магазину'
admin.site.index_title = 'Панель керування'

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include(('django_shop.urls', 'shop'), namespace='shop')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += staticfiles_urlpatterns()
