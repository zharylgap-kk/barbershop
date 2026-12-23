from datetime import date
from django.core.exceptions import ValidationError
from django.http import JsonResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET
from .forms import BookingForm
from .models import Master, Service, Shop
from .services import make_booking, slots

def home(request):
    shop = Shop.objects.filter(active=True).order_by("id").first()
    if shop: return redirect("shop", slug=shop.slug)
    return render(request, "booking/empty.html")

def shop_page(request, slug):
    shop = get_object_or_404(Shop, slug=slug, active=True)
    form = BookingForm(request.POST or None, shop=shop, initial={"day": timezone.localdate()})
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            booking = make_booking(shop, d["master"], d["services"], d["day"], d["time"], d["customer"], d["phone"])
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            request.session["last_booking"] = {"reference": str(booking.reference), "shop": shop.slug}
            return redirect("success", slug=shop.slug)
    return render(request, "booking/shop.html", {"shop": shop, "form": form,
        "services": Service.objects.filter(shop=shop, active=True).order_by("name"),
        "masters": Master.objects.filter(shop=shop, active=True).order_by("name"),
        "today": timezone.localdate().isoformat()})

@require_GET
def availability(request, slug):
    shop = get_object_or_404(Shop, slug=slug, active=True)
    try:
        day = date.fromisoformat(request.GET.get("day", ""))
        master = Master.objects.get(pk=int(request.GET.get("master", "")), shop=shop, active=True)
        ids = set(int(x) for x in request.GET.getlist("services"))
        services = list(Service.objects.filter(pk__in=ids, shop=shop, active=True))
        if not ids or len(services) != len(ids): raise ValueError()
    except (ValueError, Master.DoesNotExist, OverflowError):
        return JsonResponse({"slots": []}, status=400)
    minutes = sum(s.minutes for s in services)
    return JsonResponse({"slots": slots(master, day, minutes), "minutes": minutes,
                         "total": str(sum(s.price for s in services))})

def success(request, slug):
    shop = get_object_or_404(Shop, slug=slug, active=True)
    result = request.session.get("last_booking", {})
    if result.get("shop") != slug: raise Http404()
    return render(request, "booking/success.html", {"shop": shop, "reference": result["reference"]})
