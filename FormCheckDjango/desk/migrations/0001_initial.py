from django.db import migrations, models


def seed(apps, schema_editor):
    template = apps.get_model("desk", "Template")
    template.objects.create(name="ГОСТ НПИ", preset=True, options={})
    template.objects.create(name="ГОСТ 7.32–2017", preset=True, options={
        "latin": False, "dashes": False, "size": 12, "bold": True,
    })


class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [
        migrations.CreateModel(name="Template", fields=[
            ("id", models.BigAutoField(primary_key=True, serialize=False, auto_created=True, verbose_name="ID")),
            ("name", models.CharField(max_length=60, unique=True)),
            ("preset", models.BooleanField(default=False)),
            ("options", models.JSONField(default=dict)),
        ], options={"db_table": "templates", "ordering": ["-preset", "id"]}),
        migrations.CreateModel(name="Check", fields=[
            ("id", models.BigAutoField(primary_key=True, serialize=False, auto_created=True, verbose_name="ID")),
            ("profile_name", models.CharField(max_length=60)),
            ("snapshot", models.JSONField()),
            ("filename", models.CharField(max_length=255)),
            ("created", models.DateTimeField(auto_now_add=True)),
            ("template", models.ForeignKey(to="desk.template", on_delete=models.SET_NULL, null=True)),
        ], options={"db_table": "checks", "ordering": ["-id"]}),
        migrations.CreateModel(name="Issue", fields=[
            ("id", models.BigAutoField(primary_key=True, serialize=False, auto_created=True, verbose_name="ID")),
            ("location", models.CharField(max_length=110)),
            ("parameter", models.CharField(max_length=110)),
            ("actual", models.TextField()),
            ("expected", models.TextField()),
            ("excerpt", models.CharField(max_length=80, blank=True)),
            ("manual", models.BooleanField(default=False)),
            ("check", models.ForeignKey(to="desk.check", on_delete=models.CASCADE, related_name="issues")),
        ], options={"db_table": "errors", "ordering": ["id"]}),
        migrations.RunPython(seed, migrations.RunPython.noop),
    ]
