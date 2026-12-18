from django.db import models

class Template(models.Model):
    name = models.CharField(max_length=60, unique=True)
    preset = models.BooleanField(default=False)
    options = models.JSONField(default=dict)

    class Meta:
        db_table = "templates"
        ordering = ["-preset", "id"]

    def __str__(self):
        return self.name


class Check(models.Model):
    template = models.ForeignKey(Template, on_delete=models.SET_NULL, null=True)
    profile_name = models.CharField(max_length=60)
    snapshot = models.JSONField()
    filename = models.CharField(max_length=255)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "checks"
        ordering = ["-id"]


class Issue(models.Model):
    check = models.ForeignKey(Check, on_delete=models.CASCADE, related_name="issues")
    location = models.CharField(max_length=110)
    parameter = models.CharField(max_length=110)
    actual = models.TextField()
    expected = models.TextField()
    excerpt = models.CharField(max_length=80, blank=True)
    manual = models.BooleanField(default=False)

    class Meta:
        db_table = "errors"
        ordering = ["id"]
