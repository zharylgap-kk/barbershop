import re
from django import forms
from django.core.exceptions import ValidationError
from .models import Master, Service

class BookingForm(forms.Form):
    services = forms.ModelMultipleChoiceField(queryset=Service.objects.none(), label="Услуги",
                                               widget=forms.CheckboxSelectMultiple)
    master = forms.ModelChoiceField(queryset=Master.objects.none(), label="Мастер")
    day = forms.DateField(label="Дата", input_formats=["%Y-%m-%d"], widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}))
    time = forms.TimeField(label="Время", input_formats=["%H:%M"], widget=forms.TimeInput(format="%H:%M", attrs={"type": "time", "step": 900}))
    customer = forms.CharField(label="Имя", max_length=100, widget=forms.TextInput(attrs={"autocomplete": "name"}))
    phone = forms.CharField(label="Телефон", max_length=24, widget=forms.TextInput(attrs={"type": "tel", "autocomplete": "tel", "placeholder": "+7"}))
    def __init__(self, *args, shop, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["services"].queryset = Service.objects.filter(shop=shop, active=True).order_by("name")
        self.fields["master"].queryset = Master.objects.filter(shop=shop, active=True).order_by("name")
    def clean_phone(self):
        value = self.cleaned_data["phone"]
        if not 10 <= len(re.sub(r"[^0-9]", "", value)) <= 15:
            raise ValidationError("Введите номер с кодом страны.")
        return value

class BlockForm(forms.Form):
    master = forms.ModelChoiceField(queryset=Master.objects.none(), label="Мастер")
    day = forms.DateField(label="Дата", input_formats=["%Y-%m-%d"], widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}))
    start = forms.TimeField(label="С", input_formats=["%H:%M"], widget=forms.TimeInput(format="%H:%M", attrs={"type": "time", "step": 900}))
    end = forms.TimeField(label="До", input_formats=["%H:%M"], widget=forms.TimeInput(format="%H:%M", attrs={"type": "time", "step": 900}))
    reason = forms.CharField(label="Причина", required=False, max_length=120)
    def __init__(self, *args, shop, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["master"].queryset = Master.objects.filter(shop=shop).order_by("name")
