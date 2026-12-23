from datetime import datetime, time, timedelta
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils import timezone
from .forms import BlockForm, BookingForm
from .models import Shop, Membership, Service, Master, Shift, Booking, Block
from .services import local_dt, make_block, make_booking

def membership_shop(user):
    return Membership.objects.filter(user=user).values_list("shop_id", flat=True).first()

def selected_shop(request):
    if request.user.is_superuser:
        slug = request.GET.get("shop") or request.POST.get("shop")
        return Shop.objects.filter(slug=slug).first() if slug else Shop.objects.order_by("id").first()
    return Shop.objects.filter(pk=membership_shop(request.user)).first()

class BookingAdminSite(admin.AdminSite):
    site_header = "Управление барбершопом"
    site_title = "Барбершоп"
    index_title = "Панель управления"
    index_template = "admin/booking_index.html"
    def has_permission(self, request):
        return super().has_permission(request) and (request.user.is_superuser or bool(membership_shop(request.user)))
    def get_urls(self):
        return [path("schedule/", self.admin_view(self.schedule), name="schedule")] + super().get_urls()
    def schedule(self, request):
        shop = selected_shop(request)
        if not shop: raise PermissionDenied("Барбершоп не выбран.")
        try:
            day = datetime.strptime(request.GET.get("day", ""), "%Y-%m-%d").date()
        except ValueError:
            day = timezone.localdate()
        block_form = BlockForm(shop=shop, prefix="block", initial={"day": day})
        booking_form = BookingForm(shop=shop, prefix="booking", initial={"day": day})
        if request.method == "POST":
            action = request.POST.get("action")
            try:
                if action == "block":
                    block_form = BlockForm(request.POST, shop=shop, prefix="block")
                    if block_form.is_valid():
                        d = block_form.cleaned_data
                        make_block(shop, d["master"], d["day"], d["start"], d["end"], d["reason"])
                        messages.success(request, "Интервал закрыт.")
                        return redirect(reverse("booking_admin:schedule") + "?shop=" + shop.slug + "&day=" + d["day"].isoformat())
                elif action == "book":
                    booking_form = BookingForm(request.POST, shop=shop, prefix="booking")
                    if booking_form.is_valid():
                        d = booking_form.cleaned_data
                        make_booking(shop, d["master"], d["services"], d["day"], d["time"], d["customer"], d["phone"])
                        messages.success(request, "Запись добавлена.")
                        return redirect(reverse("booking_admin:schedule") + "?shop=" + shop.slug + "&day=" + d["day"].isoformat())
                elif action in ("confirm", "cancel", "unblock"):
                    with transaction.atomic():
                        if action == "unblock":
                            obj = get_object_or_404(Block, pk=request.POST.get("id"), shop=shop)
                            obj.delete()
                        else:
                            obj = get_object_or_404(Booking.objects.select_for_update(), pk=request.POST.get("id"), shop=shop)
                            if obj.status == "cancelled" or (action == "confirm" and obj.status != "pending"):
                                raise ValidationError("Статус записи уже изменился.")
                            obj.status = "confirmed" if action == "confirm" else "cancelled"
                            obj.save(update_fields=["status"])
                    messages.success(request, "Расписание обновлено.")
                    return redirect(reverse("booking_admin:schedule") + "?shop=" + shop.slug + "&day=" + day.isoformat())
            except ValidationError as exc:
                messages.error(request, " ".join(exc.messages))
        start = local_dt(day, datetime.min.time())
        end = local_dt(day + timedelta(days=1), datetime.min.time())
        bookings = Booking.objects.filter(shop=shop, starts_at__lt=end, ends_at__gt=start).exclude(status="cancelled").select_related("master")
        blocks = Block.objects.filter(shop=shop, starts_at__lt=end, ends_at__gt=start).select_related("master")
        entries = sorted([*bookings, *blocks], key=lambda x: x.starts_at)
        context = {**self.each_context(request), "title": "Расписание", "shop": shop, "day": day,
            "shops": Shop.objects.order_by("name") if request.user.is_superuser else [],
            "entries": entries, "block_form": block_form, "booking_form": booking_form}
        return TemplateResponse(request, "admin/schedule.html", context)

shop_admin = BookingAdminSite(name="booking_admin")

class ScopedAdmin(admin.ModelAdmin):
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs if request.user.is_superuser else qs.filter(shop_id=membership_shop(request.user))
    def get_exclude(self, request, obj=None):
        fields = list(super().get_exclude(request, obj) or [])
        return fields + ([] if request.user.is_superuser else ["shop"])
    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "master" and not request.user.is_superuser:
            kwargs["queryset"] = Master.objects.filter(shop_id=membership_shop(request.user))
        return super().formfield_for_foreignkey(db_field, request, **kwargs)
    def save_model(self, request, obj, form, change):
        if not request.user.is_superuser: obj.shop_id = membership_shop(request.user)
        super().save_model(request, obj, form, change)

@admin.register(Shop, site=shop_admin)
class ShopAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "active")
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs if request.user.is_superuser else qs.filter(pk=membership_shop(request.user))
    def has_add_permission(self, request): return request.user.is_superuser
    def has_delete_permission(self, request): return request.user.is_superuser
    def get_readonly_fields(self, request, obj=None):
        return () if request.user.is_superuser else ("slug", "active")

@admin.register(Service, site=shop_admin)
class ServiceAdmin(ScopedAdmin):
    list_display = ("name", "price", "minutes", "active")

@admin.register(Master, site=shop_admin)
class MasterAdmin(ScopedAdmin):
    list_display = ("name", "specialty", "active")

@admin.register(Shift, site=shop_admin)
class ShiftAdmin(ScopedAdmin):
    list_display = ("master", "weekday", "start", "end")

class ReadOnlyAdmin(ScopedAdmin):
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False

@admin.register(Booking, site=shop_admin)
class BookingAdmin(ReadOnlyAdmin):
    list_display = ("customer", "master", "starts_at", "ends_at", "status")
    list_filter = ("status",)

@admin.register(Block, site=shop_admin)
class BlockAdmin(ReadOnlyAdmin):
    list_display = ("master", "starts_at", "ends_at", "reason")
