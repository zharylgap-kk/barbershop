from datetime import datetime, timedelta, time
from decimal import Decimal
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from .models import Block, Booking, Master, Shift

STEP = timedelta(minutes=15)

def local_dt(day, clock):
    return timezone.make_aware(datetime.combine(day, clock))

def occupied(master, start, end):
    return (Booking.objects.filter(master=master, status__in=["pending", "confirmed"],
                                   starts_at__lt=end, ends_at__gt=start).exists()
            or Block.objects.filter(master=master, starts_at__lt=end, ends_at__gt=start).exists())

def slots(master, day, minutes):
    today = timezone.localdate()
    if not master.active or day < today or day > today + timedelta(days=30):
        return []
    shift = Shift.objects.filter(master=master, weekday=day.weekday()).first()
    if not shift: return []
    start, limit = local_dt(day, shift.start), local_dt(day, shift.end)
    duration = timedelta(minutes=minutes)
    bookings = list(Booking.objects.filter(master=master, status__in=["pending", "confirmed"],
                    starts_at__lt=limit, ends_at__gt=start).values_list("starts_at", "ends_at"))
    blocks = list(Block.objects.filter(master=master, starts_at__lt=limit, ends_at__gt=start)
                  .values_list("starts_at", "ends_at"))
    result = []
    now = timezone.now()
    while start + duration <= limit:
        end = start + duration
        if start > now and not any(start < b and end > a for a, b in bookings + blocks):
            result.append(timezone.localtime(start).strftime("%H:%M"))
        start += STEP
    return result

@transaction.atomic
def make_booking(shop, master, services, day, clock, customer, phone):
    master = Master.objects.select_for_update().get(pk=master.pk, shop=shop, active=True)
    services = list(services)
    if not services or any(s.shop_id != shop.pk or not s.active for s in services):
        raise ValidationError("Выберите доступные услуги.")
    minutes = sum(s.minutes for s in services)
    if clock.strftime("%H:%M") not in slots(master, day, minutes):
        raise ValidationError("Это время уже занято или недоступно. Выберите другое.")
    start = local_dt(day, clock)
    end = start + timedelta(minutes=minutes)
    if occupied(master, start, end):
        raise ValidationError("Это время уже занято.")
    return Booking.objects.create(shop=shop, master=master, customer=customer, phone=phone,
        starts_at=start, ends_at=end, total=sum((s.price for s in services), Decimal(0)),
        services=[{"name": s.name, "price": str(s.price), "minutes": s.minutes} for s in services])

@transaction.atomic
def make_block(shop, master, day, start_clock, end_clock, reason=""):
    master = Master.objects.select_for_update().get(pk=master.pk, shop=shop)
    start, end = local_dt(day, start_clock), local_dt(day, end_clock)
    if start < timezone.now() or end <= start or any(t.minute % 15 or t.second for t in (start_clock, end_clock)):
        raise ValidationError("Проверьте будущий интервал и шаг 15 минут.")
    if occupied(master, start, end):
        raise ValidationError("Интервал пересекается с записью или блокировкой.")
    return Block.objects.create(shop=shop, master=master, starts_at=start, ends_at=end, reason=reason)
