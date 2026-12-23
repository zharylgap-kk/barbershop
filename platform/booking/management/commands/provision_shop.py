from getpass import getpass
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from booking.models import Shop, Membership

class Command(BaseCommand):
    help = "Создать барбершоп и учётную запись администратора."
    def add_arguments(self, parser):
        parser.add_argument("--name", required=True)
        parser.add_argument("--slug", required=True)
        parser.add_argument("--username", required=True)
        parser.add_argument("--address", default="")
        parser.add_argument("--phone", default="")
    @transaction.atomic
    def handle(self, *args, **opts):
        User = get_user_model()
        if Shop.objects.filter(slug=opts["slug"]).exists() or User.objects.filter(username=opts["username"]).exists():
            raise CommandError("Адрес сайта или имя пользователя уже заняты.")
        from django.core.validators import validate_slug
        validate_slug(opts["slug"])
        password = getpass("Пароль администратора: ")
        if not password or password != getpass("Повторите пароль: "):
            raise CommandError("Пароли не совпадают или пусты.")
        shop = Shop.objects.create(name=opts["name"], slug=opts["slug"], address=opts["address"], phone=opts["phone"])
        user = User.objects.create_user(username=opts["username"], password=password, is_staff=True)
        Membership.objects.create(user=user, shop=shop)
        codes = [f"{verb}_{model}" for model in ("service", "master", "shift") for verb in ("add", "change", "delete", "view")]
        codes += ["view_shop", "change_shop", "view_booking", "view_block"]
        user.user_permissions.set(Permission.objects.filter(content_type__app_label="booking", codename__in=codes))
        self.stdout.write(self.style.SUCCESS(f"Создано: /s/{shop.slug}/ и администратор {user.username}."))
