from pathlib import Path
import re
import django_htmx
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db import transaction, IntegrityError
from django.db.models import Count, Q
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST, require_http_methods

from . import checker, ui
from .forms import DocumentForm, RulesForm, options
from .models import Template, Check, Issue
from .theme import stylesheet


def style(request):
    return HttpResponse(stylesheet(), content_type="text/css; charset=utf-8")


def htmx(request):
    assets = Path(django_htmx.__file__).parent / "static"
    for filename in ["htmx.min.js", "htmx.js", "htmx*.min.js"]:
        path = next(assets.rglob(filename), None)
        if path:
            return FileResponse(path.open("rb"), content_type="application/javascript")
    raise Http404


def home(request, form=None, message="", popup=None):
    if form is None:
        selected = request.GET.get("template", "")
        first = Template.objects.first()
        pk = int(selected) if re.fullmatch(r"[0-9]{1,12}", selected) else first.pk
        form = DocumentForm(initial={"template": pk})
    return ui.layout("Проверка", ui.home(request, form, message), popup)


def profiles(request):
    return ui.layout("Шаблоны", ui.profiles(request, Template.objects.all()))


@require_http_methods(["GET", "POST"])
def editor(request, pk=None, copy=False):
    row = get_object_or_404(Template, pk=pk) if pk is not None else None
    if row and row.preset and not copy:
        raise Http404
    name = row.name if row else ""
    if copy:
        name = (name[:50] + " · копия")
    initial = options(row.options if row else {})
    form = RulesForm(request.POST if request.method == "POST" else None,
                     initial=dict(initial, name=name))
    editing = row if not copy else None
    if request.method == "POST" and form.is_valid():
        clean_name = form.cleaned_data["name"]
        if any(t.pk != getattr(editing, "pk", None) and t.name.casefold() == clean_name.casefold()
               for t in Template.objects.all()):
            form.add_error("name", "Такое название уже есть.")
        else:
            t = editing or Template()
            t.name = clean_name
            t.options = options(form.cleaned_data)
            try:
                with transaction.atomic():
                    t.save()
                return redirect(f"/?template={t.pk}")
            except IntegrityError:
                form.add_error("name", "Название уже занято.")
    settings = options(form.cleaned_data) if form.is_bound else initial
    content = ui.editor(request, form, settings, bool(editing))
    if request.headers.get("HX-Request"):
        return HttpResponse(str(content))
    return home(request, popup=content)


@require_POST
def preview(request):
    form = RulesForm(request.POST)
    form.is_valid()
    return HttpResponse(str(ui.paper(options(form.cleaned_data))))


def cache_key(check):
    return f"fixed-{check.pk}-{check.created.timestamp()}"


@require_POST
def check(request):
    form = DocumentForm(request.POST, request.FILES)
    if not form.is_valid():
        return home(request, form, "Проверь выбранный шаблон и файл.")
    template = form.cleaned_data["template"]
    rules = options(template.options)
    if form.cleaned_data["sample"]:
        filename, raw = "Учебный пример.docx", checker.sample()
    else:
        upload = form.cleaned_data["document"]
        filename, raw = upload.name, upload.read()
    try:
        problems, fixed = checker.process(raw, rules)
    except ValueError as exc:
        return home(request, form, "Не удалось прочитать DOCX. " + str(exc)[:120])
    except Exception:
        return home(request, form, "Не удалось прочитать документ. Открой его в Word и пересохрани в формате DOCX.")
    with transaction.atomic():
        result = Check.objects.create(template=template, profile_name=template.name,
                                      snapshot=rules, filename=filename)
        Issue.objects.bulk_create([Issue(check=result, **values) for values in problems], batch_size=100)
    cache.set(cache_key(result), fixed)
    return redirect("report", pk=result.pk)


def history(request):
    term = request.GET.get("q", "").strip()[:100]
    reports = Check.objects.annotate(total=Count("issues")).order_by("-pk")
    if term:
        pattern = re.escape(term)
        reports = reports.filter(Q(filename__iregex=pattern) | Q(profile_name__iregex=pattern))
    page = Paginator(reports, 20).get_page(request.GET.get("page"))
    return ui.layout("История", ui.history(request, page, term))


def report(request, pk):
    item = get_object_or_404(Check, pk=pk)
    rows = item.issues.all()
    total = rows.count()
    manual = rows.filter(manual=True).count()
    term = request.GET.get("q", "").strip()[:100]
    if term:
        pattern = re.escape(term)
        rows = rows.filter(Q(location__iregex=pattern) | Q(parameter__iregex=pattern) |
                           Q(excerpt__iregex=pattern) | Q(expected__iregex=pattern))
    page = Paginator(rows, 30).get_page(request.GET.get("page"))
    return ui.layout("История", ui.report(request, item, page, term, total, manual, cache.has_key(cache_key(item))))


def download(request, pk):
    item = get_object_or_404(Check, pk=pk)
    if request.GET.get("txt"):
        lines = [item.filename, item.profile_name, ""]
        for issue in item.issues.all():
            lines.append(f"{issue.location} / {issue.parameter} / {issue.actual} → {issue.expected}")
            if issue.excerpt:
                lines.append(issue.excerpt)
            if issue.manual:
                lines.append("Проверь вручную.")
            lines.append("")
        response = HttpResponse("\n".join(lines).encode("utf-8-sig"), content_type="text/plain; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="report-{pk}.txt"'
        return response
    fixed = cache.get(cache_key(item))
    if fixed is None:
        return redirect("report", pk=pk)
    response = HttpResponse(fixed, content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    response["Content-Disposition"] = f'attachment; filename="fixed-{pk}.docx"'
    return response


@require_http_methods(["GET", "POST"])
def remove(request, kind, pk):
    if kind == "template":
        row = get_object_or_404(Template, pk=pk, preset=False)
        label, back = row.name, "profiles"
    elif kind == "report":
        row = get_object_or_404(Check, pk=pk)
        label, back = row.filename, "history"
    else:
        raise Http404
    if request.method == "POST":
        if kind == "report":
            cache.delete(cache_key(row))
        row.delete()
        return redirect(back)
    return ui.layout("Шаблоны" if kind == "template" else "История", ui.confirm(request, label, back))
