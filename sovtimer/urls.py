"""App URLs — Sovereignty Structures Timer."""

from django.urls import path

from sovtimer import views

app_name = "sovtimer"

urlpatterns = [
    path("", views.index, name="index"),
]
