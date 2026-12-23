import uuid
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models

class Shop(models.Model):
    name = models.CharField("Название", max_length=120)
    slug = models.SlugField("Адрес сайта", unique=True)
    address = models.CharField("Адрес", max_length=240, blank=True)
    phone = models.CharField("WhatsApp", max_length=24, blank=True)
    active = models.BooleanField("Опубликован", default=True)
    def __str__(self): return self.name
    class Meta:
        verbose_name = "Барбершоп"
        verbose_name_plural = "Барбершопы"

class Membership(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    shop = models.ForeignKey(Shop, on_delete=models.CASCADE)

class Service(models.Model):
    shop = models.ForeignKey(Shop, on_delete=models.CASCADE)
    name = models.CharField("Услуга", max_length=120)
    price = models.DecimalField("Цена, ₸", max_digits=10, decimal_places=0, validators=[MinValueValidator(0)])
    minutes = models.PositiveSmallIntegerField("Длительность, мин", default=60, validators=[MinValueValidator(15), MaxValueValidator(720)])
    active = models.BooleanField("Доступна", default=True)
    def clean(self):
        if self.minutes and self.minutes % 15:
            raise ValidationError({"minutes": "Укажите длительность с шагом 15 минут."})
    def __str__(self): return self.name
    class Meta:
        verbose_name = "Услуга"
        verbose_name_plural = "Услуги"

class Master(models.Model):
    shop = models.ForeignKey(Shop, on_delete=models.CASCADE)
    name = models.CharField("Имя мастера", max_length=100)
    specialty = models.CharField("Специализация", max_length=160, blank=True)
    active = models.BooleanField("Принимает записи", default=True)
    def __str__(self): return self.name
    class Meta:
        verbose_name = "Мастер"
        verbose_name_plural = "Мастера"

class Shift(models.Model):
    WEEKDAYS = [(0, "Понедельник"), (1, "Вторник"), (2, "Среда"), (3, "Четверг"),
                (4, "Пятница"), (5, "Суббота"), (6, "Воскресенье")]
    shop = models.ForeignKey(Shop, on_delete=models.CASCADE)
    master = models.ForeignKey(Master, on_delete=models.CASCADE, related_name="shifts", verbose_name="Мастер")
    weekday = models.PositiveSmallIntegerField("День недели", choices=WEEKDAYS)
    start = models.TimeField("Начало")
    end = models.TimeField("Конец")
    def clean(self):
        if self.start and self.end and self.start >= self.end:
            raise ValidationError("Конец смены должен быть позже начала.")
        if self.master_id and self.shop_id and self.master.shop_id != self.shop_id:
            raise ValidationError("Мастер относится к другому барбершопу.")
        for field in ("start", "end"):
            t = getattr(self, field)
            if t and (t.minute % 15 or t.second):
                raise ValidationError({field: "Используйте шаг 15 минут."})
    def __str__(self): return f"{self.master} · {self.get_weekday_display()}"
    class Meta:
        verbose_name = "Смена"
        verbose_name_plural = "Рабочие смены"
        constraints = [models.UniqueConstraint(fields=["master", "weekday"], name="one_shift_per_day")]

class Booking(models.Model):
    STATUS = [("pending", "Новая"), ("confirmed", "Подтверждена"), ("cancelled", "Отменена")]
    shop = models.ForeignKey(Shop, on_delete=models.CASCADE)
    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    master = models.ForeignKey(Master, on_delete=models.PROTECT, verbose_name="Мастер")
    customer = models.CharField("Имя клиента", max_length=100)
    phone = models.CharField("Телефон", max_length=24)
    starts_at = models.DateTimeField("Начало")
    ends_at = models.DateTimeField("Конец")
    services = models.JSONField("Услуги на момент записи", default=list)
    total = models.DecimalField("Стоимость, ₸", max_digits=12, decimal_places=0)
    status = models.CharField("Статус", max_length=12, choices=STATUS, default="pending")
    created_at = models.DateTimeField("Создана", auto_now_add=True)
    def __str__(self): return f"{self.customer} · {self.master}"
    class Meta:
        verbose_name = "Запись"
        verbose_name_plural = "Записи"
        indexes = [models.Index(fields=["master", "starts_at", "ends_at"])]

class Block(models.Model):
    shop = models.ForeignKey(Shop, on_delete=models.CASCADE)
    master = models.ForeignKey(Master, on_delete=models.PROTECT, verbose_name="Мастер")
    starts_at = models.DateTimeField("Начало")
    ends_at = models.DateTimeField("Конец")
    reason = models.CharField("Причина", max_length=120, blank=True)
    def __str__(self): return f"{self.master} · {self.starts_at:%d.%m %H:%M}"
    class Meta:
        verbose_name = "Блокировка"
        verbose_name_plural = "Блокировки"
        indexes = [models.Index(fields=["master", "starts_at", "ends_at"])]
