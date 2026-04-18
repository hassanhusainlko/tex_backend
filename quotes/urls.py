from rest_framework.routers import DefaultRouter
from .views import QuoteViewSet

router = DefaultRouter()
router.register(r"", QuoteViewSet, basename="quotes")

urlpatterns = router.urls
