"""Проверка документа в памяти. Вход и выход — байты DOCX."""
import re
from copy import deepcopy
from io import BytesIO
from zipfile import ZipFile

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, Mm, RGBColor, Length
from docx.table import Table
from docx.text.paragraph import Paragraph
from docx.text.run import Run

from .forms import ALIGN

ALIGNS = {"justify": Align.JUSTIFY, "center": Align.CENTER, "left": Align.LEFT, "right": Align.RIGHT}
SECTION = {
    "Введение": r"введение",
    "Заключение": r"заключение",
    "Список литературы": r"список (?:использованн[а-я]+ )?(?:литературы|источников)|библиографический список",
}


def sample():
    doc = Document()
    doc.add_heading("Введение", 1)
    run = doc.add_paragraph().add_run("Проверка  работы — это пример Word документа.")
    run.font.name = "Arial"
    run.font.size = Pt(11)
    run.font.color.rgb = RGBColor(40, 80, 175)
    doc.add_paragraph("Таблица 1 - Результаты эксперимента")
    table = doc.add_table(rows=2, cols=2)
    table.style = "Table Grid"
    for row, values in zip(table.rows, [("Опыт", "Результат"), ("1", "25")]):
        for cell, value in zip(row.cells, values):
            cell.text = value
    doc.add_heading("Заключение", 1)
    doc.add_paragraph("Получены результаты эксперимента.")
    doc.add_heading("Список литературы", 1)
    doc.add_paragraph("1. Пример описания источника. Москва, 2025.")
    buffer = BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def styles(style):
    seen = set()
    while style is not None and style.style_id not in seen:
        seen.add(style.style_id)
        yield style
        style = style.base_style


def value(objects, key, fallback=None):
    for obj in objects:
        result = getattr(obj, key)
        if result is not None:
            return result
    return fallback


def italic_parts(text):
    return [(part, bool(re.match("[A-Za-z]", part)))
            for part in re.findall("[A-Za-z]+|[^A-Za-z]+", text)]


def fix_italic(run, parts):
    last = run._r
    for i, (part, italic) in enumerate(parts):
        if i:
            new = deepcopy(run._r)
            last.addnext(new)
            last = new
        piece = Run(last, run._parent)
        piece.text = part
        piece.italic = italic


def has_page(footer):
    codes = footer._element.xpath(".//w:instrText/text() | .//w:fldSimple/@w:instr")
    return any(re.search(r"\bPAGE\b", code, re.I) for code in codes)


def process(raw, rules):
    with ZipFile(BytesIO(raw)) as archive:
        files = archive.infolist()
        if len(files) > 2500 or sum(f.file_size for f in files) > 90 * 1024**2:
            raise ValueError("Слишком большой объём после распаковки.")
        if "word/document.xml" not in archive.namelist():
            raise ValueError("Это не документ Word.")
    doc = Document(BytesIO(raw))
    issues = []
    seen = set()

    def note(place, label, actual, expected, excerpt="", manual=False):
        key = (place, label, str(actual), str(expected))
        if key in seen:
            return
        if len(issues) >= 15000:
            raise ValueError("В документе слишком много замечаний. Проверь его по частям.")
        seen.add(key)
        issues.append(dict(location=place[:110], parameter=label, actual=str(actual),
                           expected=str(expected), excerpt=excerpt[:80], manual=manual))

    for num, section in enumerate(doc.sections, 1):
        place = f"Раздел {num}"
        for side, label in [("left", "Слева"), ("right", "Справа"), ("top", "Сверху"), ("bottom", "Снизу")]:
            margin = getattr(section, side + "_margin")
            if margin is None or abs(margin.mm - rules[side]) > 0.3:
                note(place, label, f"{margin.mm:.1f} мм" if margin is not None else "Не задано", f"{rules[side]:g} мм")
                setattr(section, side + "_margin", Mm(rules[side]))
        if rules["pages"]:
            footer = section.footer
            if not has_page(footer):
                note(place, "Нумерация", "Поле PAGE не найдено", "Номер внизу по центру", manual=True)
            else:
                for paragraph in footer.paragraphs:
                    if has_page(paragraph) and paragraph.alignment != Align.CENTER:
                        note(place, "Номер страницы", "Проверь выравнивание", "По центру", manual=True)

    def format_paragraph(p, place, role):
        text = p.text.strip()
        if not text or role == "heading" and not rules["headings"]:
            return
        def problem(field, actual, expected, manual=False):
            note(place, field, actual, expected, text, manual)

        chain = list(styles(p.style))
        fmt = p.paragraph_format
        pf = [fmt] + [s.paragraph_format for s in chain]
        if role in ("body", "heading"):
            alignment = rules["align"] if role == "body" else "center"
            found = value(pf, "alignment", Align.LEFT)
            if found != ALIGNS[alignment]:
                old = next((ALIGN[k] for k, v in ALIGNS.items() if v == found), str(found))
                problem("Выравнивание", old, ALIGN[alignment])
                p.alignment = ALIGNS[alignment]
            for field, title, target, unit in [
                ("first_line_indent", "Первая строка", rules["indent"] if role == "body" else 0, "см"),
                ("left_indent", "Отступ слева", 0, "см"), ("right_indent", "Отступ справа", 0, "см"),
                ("space_before", "Перед абзацем", rules["before"], "пт"),
                ("space_after", "После абзаца", rules["after"], "пт")
            ]:
                amount = value(pf, field, Pt(0))
                number = amount.cm if unit == "см" else amount.pt
                if abs(number - target) > 0.035:
                    problem(title, f"{number:.2f} {unit}", f"{target:g} {unit}")
                    setattr(fmt, field, Cm(target) if unit == "см" else Pt(target))
            line = value(pf, "line_spacing", 1.0)
            if isinstance(line, Length) or abs(line - rules["line"]) > 0.01:
                problem("Межстрочный интервал", f"{line.pt:g} пт" if isinstance(line, Length) else f"{line:g}",
                        f'{rules["line"]:g}')
                fmt.line_spacing = rules["line"]

        size = rules[{"cell": "small", "caption": "small", "heading": "heading"}.get(role, "size")]
        previous_space = False
        for run in list(p.runs):
            if not run.text:
                continue
            fonts = [run.font] + [s.font for s in styles(run.style)] + [s.font for s in chain]
            font = value(fonts, "name")
            if font != rules["font"]:
                problem("Шрифт", font or "Автоматический", rules["font"])
                run.font.name = rules["font"]
            fs = value(fonts, "size")
            if fs is None or abs(fs.pt - size) > 0.1:
                problem("Кегль", f"{fs.pt:g} пт" if fs is not None else "Автоматический", f"{size:g} пт")
                run.font.size = Pt(size)
            if rules["black"]:
                color = next((c.color for c in fonts if c.color.type is not None), None)
                if color is not None and color.rgb is not None and str(color.rgb) != "000000":
                    problem("Цвет шрифта", "#" + str(color.rgb), "Чёрный")
                    run.font.color.rgb = RGBColor(0, 0, 0)
            if role == "heading" and bool(value(fonts, "bold", False)) != rules["bold"]:
                problem("Заголовок", "Обычный" if rules["bold"] else "Жирный",
                        "Жирный" if rules["bold"] else "Обычный")
                run.bold = rules["bold"]
            safe = all(node.tag in (qn("w:t"), qn("w:rPr")) for node in run._r)
            updated = run.text
            if rules["dashes"] and "—" in updated:
                problem("Длинное тире", "—", "-", not safe)
                updated = updated.replace("—", "-")
            if rules["spaces"]:
                changed = re.sub(" {2,}", " ", updated)
                if previous_space:
                    changed = changed.lstrip(" ")
                if changed != updated:
                    problem("Пробелы", "Несколько подряд", "Один пробел", not safe)
                updated = changed
                if updated:
                    previous_space = updated.endswith(" ")
            if safe and run.text != updated:
                run.text = updated
            if rules["latin"] and updated:
                parts = italic_parts(updated)
                if any(it != bool(value(fonts, "italic", False)) for _, it in parts):
                    problem("Курсив", "Неверное начертание", "Только латиница", not safe)
                    if safe:
                        fix_italic(run, parts)

    blocks = list(doc.iter_inner_content())
    titles = []
    bibliography = False
    source_no = 0
    table_no = 0
    paragraph_no = 0

    def neighbor(i):
        if 0 <= i < len(blocks) and isinstance(blocks[i], Paragraph):
            return blocks[i].text.strip()
        return ""

    for idx, block in enumerate(blocks):
        if isinstance(block, Table):
            table_no += 1
            if rules["captions"] and not re.match(r"таблица\s+\d", neighbor(idx - 1), re.I):
                note(f"Таблица {table_no}", "Подпись", "Не найдена над таблицей", "Таблица 1 - Название", manual=True)
            visited = set()
            for row_no, row in enumerate(block.rows, 1):
                for col_no, cell in enumerate(row.cells, 1):
                    if cell._tc in visited:
                        continue
                    visited.add(cell._tc)
                    for n, p in enumerate(cell.paragraphs, 1):
                        place = f"Таблица {table_no} · строка {row_no} · столбец {col_no} · абз. {n}"
                        format_paragraph(p, place, "cell")
            continue
        p = block
        paragraph_no += 1
        place = f"Абзац {paragraph_no}"
        text = p.text.strip()
        if rules["captions"] and p._p.xpath(".//w:drawing | .//w:pict"):
            if not re.match(r"(?:рисунок|рис\.)\s*\d", neighbor(idx + 1), re.I):
                note(place, "Подпись рисунка", "Не найдена под рисунком", "Рисунок 1 - Название", text, True)
        if not text:
            continue
        key = re.sub(r"^\d+(?:\.\d+)*\.?\s+", "", text.lower()).strip(" .")
        title = next((k for k, pattern in SECTION.items() if re.fullmatch(pattern, key)), None)
        if title:
            titles.append(title)
            bibliography = title == "Список литературы"
        if title or (p.style and p.style.name.lower().startswith(("heading", "заголовок"))):
            role = "heading"
            if not title:
                bibliography = False
        elif re.match(r"(таблица|рисунок|рис\.)\s*\d", text, re.I):
            role = "caption"
            if rules["captions"] and not re.match(r".*?\d+(?:\.\d+)*\s*[-–—]\s*\S", text):
                note(place, "Оформление подписи", text[:70], "Номер - Название", text, True)
        elif bibliography:
            role = "source"
            source_no += 1
            automatic = p._p.xpath("./w:pPr/w:numPr") or p.style and "list number" in p.style.name.lower()
            if rules["references"] and not automatic and not re.match(rf"^{source_no}[.)]\s+", text):
                note(place, "Нумерация источника", text[:35], f"{source_no}. Описание источника", text, True)
        else:
            role = "body"
        format_paragraph(p, place, role)
    if rules["structure"]:
        for title in SECTION:
            if title not in titles:
                note("Структура", "Раздел", "Не найден", title, manual=True)
        if all(t in titles for t in SECTION) and [titles.index(t) for t in SECTION] != sorted(titles.index(t) for t in SECTION):
            note("Структура", "Порядок разделов", "Нарушен", "Введение, заключение, список литературы", manual=True)
    if rules["references"] and "Список литературы" in titles and not source_no:
        note("Список литературы", "Источники", "Нет записей", "Добавить источники", manual=True)
    result = BytesIO()
    doc.save(result)
    return issues, result.getvalue()
