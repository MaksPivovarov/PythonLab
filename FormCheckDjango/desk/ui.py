from urllib.parse import urlencode

import htpy as h
from markupsafe import Markup
from django.http import HttpResponse
from django.middleware.csrf import get_token
from django.utils.timezone import localtime

from .forms import options, ALIGN


def token(request):
    return h.input(type="hidden", name="csrfmiddlewaretoken", value=get_token(request))


def layout(active, content, popup=None):
    links = [("Проверка", "/"), ("Шаблоны", "/profiles/"), ("История", "/history/")]
    page = h.html(lang="ru")[
        h.head[
            h.meta(charset="utf-8"),
            h.meta(name="viewport", content="width=device-width, initial-scale=1"),
            h.title[f"{active} · FormCheck"],
            h.link(rel="stylesheet", href="/style/"),
            h.script(src="/htmx.js", defer=True)[""],
        ],
        h.body[
            h.header[h.div(".bar")[
                h.a(".brand", href="/")[h.b["✓"], "FormCheck"],
                h.nav[[h.a(href=url, class_="selected" if name == active else "")[name] for name, url in links]],
                h.span(".online")["●  Локальный режим"],
            ]],
            h.main[content],
            h.div("#overlay")[popup],
        ]
    ]
    return HttpResponse("<!doctype html>" + str(page))


def modal_link(title, url, kind="button"):
    return h.a(href=url, hx_get=url, hx_target="#overlay", class_=kind)[title]


def input_field(form, key):
    field = form[key]
    return h.label(class_="switch" if getattr(field.field.widget, "input_type", "") == "checkbox" else "field")[
        field.label, Markup(str(field)), [h.small(".danger")[e] for e in field.errors]
    ]


def intro(heading, info):
    return h.div(".intro")[h.h1[heading], h.p[info]]


def home(request, form, msg):
    return [
        intro("Проверка документа", "Загрузи работу в формате DOCX и выбери требования к оформлению."),
        h.form(".grid", method="post", action="/check/", enctype="multipart/form-data")[
            token(request),
            h.section(".card")[
                h.h2[h.span(".step")["1"], "Документ Word"],
                h.label(".drop")[
                    h.strong(".sheeticon")["W"],
                    h.h3["Выбери документ на компьютере"],
                    h.span["Можно перетащить его на поле выбора"],
                    h.input(type="file", name="document", accept=".docx", aria_label="Выбрать документ"),
                    h.small["DOCX  ·  до 20 МБ"],
                ],
                h.p(".danger")[msg] if msg else None,
                [h.p(".danger")[error] for error in form.non_field_errors()],
            ],
            h.section(".card")[
                h.h2[h.span(".step")["2"], "Требования"],
                input_field(form, "template"),
                modal_link("＋ Создать шаблон", "/new/", "link"),
                h.div(".note")["Можно выбрать готовый профиль или настроить свой. Исходный документ останется без изменений."],
                h.button(".button.wide", type="submit")["Проверить документ  →"],
                h.button(".ghost.wide", type="submit", name="sample", value="1")["Попробовать на примере"],
            ],
        ],
        h.div(".row.hint")[h.span["В истории сохраняются имя файла и замечания с фрагментами текста."],
                            h.a(href="/history/")["Открыть историю →"]]
    ]


def paper(d):
    page = (f"font-family:{d['font']},serif;font-size:{d['size'] * .168:g}cqw;"
            f"padding:{d['top']/2.1:g}cqw {d['right']/2.1:g}cqw {d['bottom']/2.1:g}cqw {d['left']/2.1:g}cqw")
    body = (f"text-align:{d['align']};text-indent:{d['indent'] / .21:g}cqw;line-height:{d['line']};"
            f"margin:{d['before'] * .168:g}cqw 0 {d['after'] * .168:g}cqw")
    title = f"font-size:{d['heading'] * .168:g}cqw;font-weight:{700 if d['bold'] else 400};text-align:center"
    small = f"font-size:{d['small'] * .168:g}cqw"
    return h.div(".paperwrap")[
        h.div(".paper", style=page)[
            h.div(".guides")[
                h.div(style=title)["1 Описание работы"],
                h.div(style=body)["Цель работы заключается в изучении методов автоматической проверки оформления документов. "
                    "Для проведения эксперимента использованы отчёты студентов первого курса."],
                h.div(style=body)["В ходе исследования были рассмотрены параметры абзацев, размеры шрифта и поля страниц. "
                    "Документы подготовлены в программе ", h.em["Word"] if d["latin"] else "Word", "."],
                h.div(".caption", style=small)["Таблица 1 - Результаты эксперимента"],
                h.table(style=small)[h.tbody[[h.tr[h.td[a], h.td[b]] for a, b in
                                          [("Параметр", "Значение"), ("Документы", "24"), ("Замечания", "15")]]]],
                h.div(style=body)["Для каждого файла сформирован отдельный отчёт с перечнем найденных замечаний. "
                                  "После внесения правок документы проверены повторно."],
                h.div(style=title)["2 Выводы"],
                h.div(style=body)["Повторная проверка показала, что количество замечаний уменьшилось. "
                                  "Выбранный шаблон можно сохранить для следующих работ."],
            ], h.span(".pageno")["2"] if d["pages"] else None,
        ],
        h.small[f"{d['font']} · {d['size']:g} пт · {ALIGN[d['align']]}"]
    ]


def editor(request, form, settings, editing):
    def group(title, keys):
        return h.details(open=True)[h.summary[title], h.div(".pairs")[[input_field(form, k) for k in keys.split()]]]
    return h.div(".shade")[h.form(".modal", role="dialog", aria_modal="true", method="post", action=request.path)[
        token(request),
        h.div(".row.modhead")[h.h2["Изменить шаблон" if editing else "Новый шаблон"],
                               h.a(".cross", href="/", aria_label="Закрыть")["×"]],
        h.div(".editor")[
            h.div(".fields", hx_post="/preview/", hx_trigger="input changed delay:180ms", hx_target="#preview")[
                input_field(form, "name"),
                group("Текст и абзацы", "font align size small heading line indent before after"),
                group("Поля страницы", "left right top bottom"),
                group("Проверки", "headings bold black latin spaces dashes pages captions structure references"),
            ],
            h.div(".preview")[h.div(".row")[h.b["Предпросмотр"], h.small["Лист А4"]],
                              h.div("#preview")[paper(settings)]],
        ],
        h.div(".row.modfoot")[h.a(".ghost", href="/")["Отмена"], h.button(".button", type="submit")["Сохранить шаблон"]],
    ]]


def profiles(request, templates):
    def card(t):
        cfg = options(t.options)
        return h.section(".card")[
            h.small(".badge")["Встроенный" if t.preset else "Свой шаблон"],
            h.h2[t.name],
            h.p[f"{cfg['font']}, {cfg['size']:g} пт · {ALIGN[cfg['align']]}"],
            h.p[f"Отступ {cfg['indent']:g} см · Интервал {cfg['line']:g}"],
            h.div(".actions")[
                h.a(".ghost", href=f"/?template={t.pk}")["Применить"],
                modal_link("Копировать", f"/copy/{t.pk}/", "link"),
                None if t.preset else modal_link("Изменить", f"/edit/{t.pk}/", "link"),
                None if t.preset else h.a(".danger", href=f"/remove/template/{t.pk}/")["Удалить"],
            ]
        ]
    return [
        h.div(".row")[intro("Мои шаблоны", "Готовые профили можно скопировать и изменить."), modal_link("＋ Создать", "/new/")],
        h.div(".cards")[[card(t) for t in templates]]
    ]


def search(term, placeholder):
    return h.form(".actions", method="get")[
        h.input(type="search", name="q", placeholder=placeholder, value=term),
        h.button(".ghost", type="submit")["Найти"], h.a(href="?")["Сбросить"] if term else None]


def pages(rows, term):
    def link(n, text):
        return h.a(".ghost", href="?" + urlencode({"q": term, "page": n}))[text]
    if rows.paginator.num_pages > 1:
        return h.div(".actions")[
            link(rows.number - 1, "← Назад") if rows.has_previous() else None,
            f"{rows.number} из {rows.paginator.num_pages}",
            link(rows.number + 1, "Далее →") if rows.has_next() else None]


def history(request, rows, term):
    return [
        intro("История проверок", "Старые отчёты сохраняются даже после удаления шаблона."),
        search(term, "Найти файл или шаблон"),
        h.section(".card")[
            [h.div(".row.record")[
                h.div[h.a(href=f"/report/{c.pk}/")[c.filename],
                       h.p[f"{c.profile_name} · {localtime(c.created):%d.%m.%Y %H:%M}"]],
                h.div(".actions")[h.span(".badge")[f"Замечаний · {c.total}"],
                                  h.a(".danger", href=f"/remove/report/{c.pk}/")["Удалить"]]
            ] for c in rows] if rows else h.p["По запросу ничего не найдено." if term else "Проверок пока нет."],
            pages(rows, term)
        ]
    ]


def report(request, item, rows, term, total, manual, available):
    cfg = item.snapshot
    return [
        h.a(href="/")["← К проверке"],
        intro(item.filename, f"{item.profile_name} · {cfg['font']} · {cfg['size']:g} пт · {localtime(item.created):%d.%m.%Y %H:%M}"),
        h.div(".stats")[
            [h.div(".card")[h.small[label], h.strong[str(n)]] for label, n in
                [("Замечаний", total), ("Исправлено в копии", total-manual), ("Проверить вручную", manual)]]],
        h.div(".actions")[
            h.a(".button", href=f"/file/{item.pk}/")["Скачать исправленный DOCX"] if available else None,
            h.a(".ghost", href=f"/file/{item.pk}/?txt=1")["Скачать отчёт TXT"],
            h.a(href="/history/")["К истории"],
        ],
        h.p(".hint")["Скачай исправленную копию до остановки сервера. Время хранения до часа." if available else
                    "Временная копия больше недоступна. Для повторного исправления загрузи файл заново."],
        search(term, "Найти замечание") if total else None,
        h.section(".card")[
            [h.div(".record")[
                h.div(".row")[h.b[i.location, " · ", i.parameter],
                              h.small(".badge" if not i.manual else ".warn")["Вручную" if i.manual else "Исправлено"]],
                h.p[i.actual, "  →  ", h.b[i.expected]],
                h.small[i.excerpt] if i.excerpt else None,
            ] for i in rows] if rows else h.p["Нет совпадений." if term else "Замечаний по выбранным правилам нет."],
            pages(rows, term)
        ]
    ]


def confirm(request, name, back):
    return h.section(".card")[
        h.h2["Удалить «", name, "»?"],
        h.p["Сохранённые отчёты останутся в истории." if back == "profiles" else "Замечания этой проверки тоже будут удалены."],
        h.form(".actions", method="post")[token(request), h.a(".ghost", href=f"/{back}/")["Отмена"],
                                       h.button(".button", type="submit")["Удалить"]]]
