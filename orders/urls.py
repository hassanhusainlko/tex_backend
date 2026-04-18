from rest_framework.routers import DefaultRouter
from .views import OrderViewSet, LatexOrderViewSet, DataAnalysisOrderViewSet

router = DefaultRouter()
router.register(r"orders", OrderViewSet, basename="orders")
router.register(r"latex", LatexOrderViewSet, basename="latex")
router.register(r"data-analysis", DataAnalysisOrderViewSet, basename="data-analysis")

urlpatterns = router.urls