from rest_framework.routers import DefaultRouter

from .views import NovelViewSet

router = DefaultRouter()
router.register("novels", NovelViewSet, basename="novel")

urlpatterns = router.urls
