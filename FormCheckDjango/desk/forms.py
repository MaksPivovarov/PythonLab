from django import forms
from .models import Template

FONTS = ["Times New Roman", "Arial", "Calibri", "Cambria", "Georgia"]
ALIGN = {"justify": "По ширине", "center": "По центру", "left": "По левому краю", "right": "По правому краю"}


def number(label, default, low, high, step=1):
    return forms.FloatField(label=label, initial=default, min_value=low, max_value=high,
                            widget=forms.NumberInput(attrs={"step": step}))


def switch(label):
    return forms.BooleanField(required=False, initial=True, label=label)


class RulesForm(forms.Form):
    name = forms.CharField(label="Название шаблона", max_length=60)
    font = forms.ChoiceField(label="Шрифт", choices=[(x, x) for x in FONTS], initial=FONTS[0])
    align = forms.ChoiceField(label="Выравнивание", choices=list(ALIGN.items()), initial="justify")
    size = number("Текст, пт", 14, 8, 30)
    small = number("Таблицы и подписи, пт", 12, 8, 26)
    heading = number("Заголовки, пт", 14, 8, 36)
    line = number("Межстрочный", 1.5, 1, 3, 0.05)
    indent = number("Первая строка, см", 1.25, 0, 5, 0.05)
    before = number("До абзаца, пт", 0, 0, 48, 0.5)
    after = number("После абзаца, пт", 0, 0, 48, 0.5)
    left = number("Слева, мм", 30, 0, 60)
    right = number("Справа, мм", 15, 0, 60)
    top = number("Сверху, мм", 20, 0, 60)
    bottom = number("Снизу, мм", 20, 0, 60)
    headings = switch("Оформление заголовков")
    bold = switch("Полужирные заголовки")
    black = switch("Чёрный текст")
    latin = switch("Курсив только для латиницы")
    spaces = switch("Двойные пробелы")
    dashes = switch("Замена длинного тире на дефис")
    pages = switch("Номер страницы по центру снизу")
    structure = switch("Введение, заключение и список литературы")
    references = switch("Нумерация источников")
    captions = switch("Подписи рисунков и таблиц")


def options(data):
    defaults = {k: f.initial for k, f in RulesForm.base_fields.items() if k != "name"}
    defaults.update({k: v for k, v in data.items() if k in defaults})
    return defaults


class DocumentForm(forms.Form):
    template = forms.ModelChoiceField(Template.objects.all(), label="Шаблон проверки", empty_label=None)
    document = forms.FileField(required=False, label="Документ Word")
    sample = forms.BooleanField(required=False)

    def clean(self):
        data = super().clean()
        file = data.get("document")
        if not data.get("sample"):
            if not file or not file.name.lower().endswith(".docx"):
                raise forms.ValidationError("Выбери документ Word в формате .docx.")
            if file.size > 20 * 1024 * 1024:
                raise forms.ValidationError("Размер документа превышает 20 МБ.")
        return data
