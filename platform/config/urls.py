from django.urls import include, path
from booking.admin import shop_admin

urlpatterns = [
    path("admin/", shop_admin.urls),
    path("", include("booking.urls")),
]
