from datetime import time, timedelta
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from .models import Shop, Membership, Master, Service, Shift, Booking, Block
from .services import make_booking, make_block, slots

class CalendarTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.shop = Shop.objects.create(name="Первый", slug="first")
        cls.other = Shop.objects.create(name="Второй", slug="second")
        cls.master = Master.objects.create(shop=cls.shop, name="Арман")
        cls.foreign_master = Master.objects.create(shop=cls.other, name="Другой")
        cls.service = Service.objects.create(shop=cls.shop, name="Стрижка", price=5000, minutes=60)
        cls.foreign_service = Service.objects.create(shop=cls.other, name="Борода", price=3000, minutes=30)
        cls.day = timezone.localdate() + timedelta(days=2)
        for m in (cls.master, cls.foreign_master):
            Shift.objects.create(shop=m.shop, master=m, weekday=cls.day.weekday(), start=time(10), end=time(19))
        cls.user = get_user_model().objects.create_user(username="manager", password="test-password", is_staff=True)
        Membership.objects.create(user=cls.user, shop=cls.shop)

    def test_booking_and_block_exclude_overlaps(self):
        make_block(self.shop, self.master, self.day, time(14), time(15), "Перерыв")
        self.assertNotIn("13:30", slots(self.master, self.day, 60))
        self.assertNotIn("14:45", slots(self.master, self.day, 60))
        self.assertIn("15:00", slots(self.master, self.day, 60))
        with self.assertRaises(ValidationError):
            make_booking(self.shop, self.master, [self.service], self.day, time(14), "Тест", "+77000000000")
        b = make_booking(self.shop, self.master, [self.service], self.day, time(15), "Тест", "+77000000000")
        self.assertEqual(b.total, 5000)
        with self.assertRaises(ValidationError):
            make_block(self.shop, self.master, self.day, time(15, 30), time(16, 30))
        b.status = "cancelled"
        b.save()
        self.assertIn("15:00", slots(self.master, self.day, 60))

    def test_public_booking_and_tenant_choices(self):
        response = self.client.post(reverse("shop", args=[self.shop.slug]), {
            "services": [self.service.pk], "master": self.master.pk, "day": self.day.isoformat(),
            "time": "11:00", "customer": "Тест", "phone": "+77000000000",
        })
        self.assertRedirects(response, reverse("success", args=[self.shop.slug]))
        self.assertEqual(Booking.objects.count(), 1)
        response = self.client.get(reverse("availability", args=[self.shop.slug]),
            {"master": self.foreign_master.pk, "day": self.day.isoformat(), "services": self.service.pk})
        self.assertEqual(response.status_code, 400)
        response = self.client.get(reverse("availability", args=[self.shop.slug]),
            {"master": self.master.pk, "day": self.day.isoformat(), "services": self.foreign_service.pk})
        self.assertEqual(response.status_code, 400)

    def test_manager_dashboard_is_scoped(self):
        foreign = make_block(self.other, self.foreign_master, self.day, time(12), time(13))
        self.client.force_login(self.user)
        url = reverse("booking_admin:schedule")
        response = self.client.get(url, {"shop": self.other.slug, "day": self.day.isoformat()})
        self.assertEqual(response.context["shop"], self.shop)
        self.assertNotContains(response, "Другой")
        response = self.client.post(url, {"action": "unblock", "id": foreign.pk, "shop": self.other.slug})
        self.assertEqual(response.status_code, 404)
        self.assertTrue(Block.objects.filter(pk=foreign.pk).exists())

    def test_manager_can_block(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("booking_admin:schedule"), {
            "action": "block", "shop": self.shop.slug, "block-master": self.master.pk,
            "block-day": self.day.isoformat(), "block-start": "12:00", "block-end": "13:00",
            "block-reason": "Перерыв",
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Block.objects.filter(shop=self.shop).count(), 1)
