from django.urls import path
from desk import views

urlpatterns = [
    path("", views.home, name="home"),
    path("check/", views.check, name="check"),
    path("profiles/", views.profiles, name="profiles"),
    path("new/", views.editor, name="new"),
    path("edit/<int:pk>/", views.editor, name="edit"),
    path("copy/<int:pk>/", views.editor, {"copy": True}, name="copy"),
    path("preview/", views.preview, name="preview"),
    path("history/", views.history, name="history"),
    path("report/<int:pk>/", views.report, name="report"),
    path("file/<int:pk>/", views.download, name="download"),
    path("remove/<str:kind>/<int:pk>/", views.remove, name="remove"),
    path("style/", views.style),
    path("htmx.js", views.htmx),
]
