"""SiderealEcho URL 路由。"""
from django.contrib import admin
from django.urls import include, path

from apps.library.views import health

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health, name="health"),
    path("api/", include("apps.library.urls")),
    path("api/", include("apps.rag.urls")),
    path("api/", include("apps.characters.urls")),
    path("api/", include("apps.chat.urls")),
    path("api/", include("apps.finetune.urls")),
]
