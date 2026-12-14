"""Rutas de autenticación: /api/v1/auth/..."""
from rest_framework_simplejwt.views import TokenRefreshView

from django.urls import path

from . import views

app_name = "autenticacion"

urlpatterns = [
    path("registro/", views.RegistroView.as_view(), name="registro"),
    path("login/", views.LoginView.as_view(), name="login"),
    path("google/", views.GoogleView.as_view(), name="google"),
    path(
        "activacion/reenviar/",
        views.ReenviarActivacionView.as_view(),
        name="activacion_reenviar",
    ),
    path(
        "token/refrescar/",
        TokenRefreshView.as_view(),
        name="token_refrescar",
    ),
    path("logout/", views.LogoutView.as_view(), name="logout"),
    path(
        "contrasena/recuperar/",
        views.RecuperarContrasenaView.as_view(),
        name="contrasena_recuperar",
    ),
    path(
        "contrasena/restablecer/",
        views.RestablecerContrasenaView.as_view(),
        name="contrasena_restablecer",
    ),
]
