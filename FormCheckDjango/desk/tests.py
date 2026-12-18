from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from docx import Document

from . import checker
from .forms import options
from .models import Check, Issue, Template


class FlowTests(TestCase):
    def setUp(self):
        self.base = Template.objects.get(name="ГОСТ НПИ")

    def test_screens(self):
        for url in ["/", "/history/", "/profiles/", "/new/", "/style/", "/htmx.js"]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_protected(self):
        self.assertEqual(self.client.post(f"/remove/template/{self.base.pk}/").status_code, 404)
        self.assertEqual(self.client.post(f"/edit/{self.base.pk}/").status_code, 404)

    def test_preview_does_not_save(self):
        before = Template.objects.count()
        resp = self.client.post("/preview/", dict(options({}), name="Изменения", font="Arial"))
        self.assertContains(resp, "Arial")
        self.assertEqual(Template.objects.count(), before)

    def test_custom(self):
        form = dict(options({}), name="Курсовая", font="Arial", left=33)
        self.assertEqual(self.client.post("/new/", form).status_code, 302)
        item = Template.objects.get(name="Курсовая")
        self.assertEqual(item.options["left"], 33)
        self.client.post("/new/", dict(form, name="курсовая"))
        self.assertEqual(Template.objects.filter(preset=False).count(), 1)
        self.client.post("/check/", {"template": item.pk, "sample": "1"})
        result = Check.objects.get()
        self.client.post(f"/edit/{item.pk}/", dict(form, name="Новое", left=22))
        self.assertEqual(Template.objects.get(pk=item.pk).options["left"], 22)
        self.client.post(f"/remove/template/{item.pk}/")
        result.refresh_from_db()
        self.assertIsNone(result.template)
        self.assertEqual(result.snapshot["left"], 33)
        self.assertContains(self.client.get("/history/", {"q": "КУРСОВАЯ"}), result.filename)

    def test_download(self):
        upload = SimpleUploadedFile("test.docx", checker.sample())
        self.assertEqual(self.client.post("/check/", {"template": self.base.pk, "document": upload}).status_code, 302)
        row = Check.objects.get()
        self.assertTrue(row.issues.filter(parameter="Длинное тире").exists())
        self.assertContains(self.client.get(f"/report/{row.pk}/"), "test.docx")
        blob = self.client.get(f"/file/{row.pk}/").content
        p = Document(BytesIO(blob)).paragraphs[1]
        self.assertNotIn("—", p.text)
        self.assertNotIn("  ", p.text)
        self.assertTrue(any(r.text == "Word" and r.italic for r in p.runs))
        self.assertContains(self.client.get(f"/file/{row.pk}/?txt=1"), "test.docx")
        self.client.post(f"/remove/report/{row.pk}/")
        self.assertFalse(Issue.objects.exists())

    def test_invalid_upload(self):
        for name in ["file.txt", "fake.docx"]:
            self.client.post("/check/", {"template": self.base.pk, "document": SimpleUploadedFile(name, b"wrong")})
        self.assertFalse(Check.objects.exists())

    def test_toggles(self):
        issues, data = checker.process(checker.sample(), options({"dashes": False, "spaces": False}))
        self.assertIn("—", Document(BytesIO(data)).paragraphs[1].text)
        self.assertFalse(any(i["parameter"] == "Пробелы" for i in issues))
