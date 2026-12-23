from datetime import time
from django.core.management.base import BaseCommand
from django.db import transaction
from booking.models import Shop, Service, Master, Shift

class Command(BaseCommand):
    help = "Добавить демонстрационный барбершоп, если его ещё нет."
    @transaction.atomic
    def handle(self, *args, **opts):
        shop, created = Shop.objects.get_or_create(slug="demo", defaults={"name": "Барбершоп", "address": "Атырау"})
        if not created:
            self.stdout.write("Демонстрационный барбершоп уже существует.")
            return
        for name, price, minutes in [("Стрижка", 5000, 60), ("Борода", 3000, 30), ("Бритьё", 2000, 30), ("Детская стрижка", 1500, 45)]:
            Service.objects.create(shop=shop, name=name, price=price, minutes=minutes)
        for name, days, start, end in [("Арман", [0,1,2,3,4,5], 10, 19), ("Данияр", [1,2,3,4,5,6], 11, 20), ("Руслан", [0,2,4,5,6], 10, 21)]:
            master = Master.objects.create(shop=shop, name=name)
            for day in days:
                Shift.objects.create(shop=shop, master=master, weekday=day, start=time(start), end=time(end))
        self.stdout.write(self.style.SUCCESS("Демо-страница /s/demo/ готова."))
