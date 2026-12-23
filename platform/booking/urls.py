from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("s/<slug:slug>/", views.shop_page, name="shop"),
    path("s/<slug:slug>/availability/", views.availability, name="availability"),
    path("s/<slug:slug>/success/", views.success, name="success"),
]
