from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("items", views.ItemViewSet, basename="maintenance-item")
router.register("rules", views.RuleViewSet, basename="maintenance-rule")
router.register("schedules", views.ScheduleViewSet, basename="maintenance-schedule")
router.register("reminders", views.ReminderViewSet, basename="maintenance-reminder")
router.register("records", views.ServiceRecordViewSet, basename="service-record")
router.register("corrections", views.CorrectionViewSet, basename="service-correction")
urlpatterns = router.urls
