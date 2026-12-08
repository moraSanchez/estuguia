"""Activación de la cuenta por correo (registro con correo y contraseña).

- «Revisá tu correo»: aviso después de registrarse, con reenvío.
- Reenvío del enlace, con espera mínima y tope por hora.
- Enlace de activación: el GET solo valida y muestra la pantalla; la
  activación y el inicio de sesión van por POST (la página lo envía
  sola). Así, los filtros de correo que abren los enlaces para
  revisarlos no quedan con una sesión iniciada.

La lógica vive en ``apps.cuentas.servicios``.
"""
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from apps.cuentas import servicios

from .views import BACKEND_SESION, SESION_ACTIVACION


def activacion_enviada(request):
    if request.user.is_authenticated:
        return redirect("web:perfil")
    return render(
        request,
        "web/cuenta/activacion.html",
        {
            "estado": "enviada",
            "email": request.session.get(SESION_ACTIVACION, ""),
            "espera_segundos": settings.ACTIVACION_REENVIO_SEGUNDOS,
            "validez_horas": settings.ACTIVACION_VALIDEZ_HORAS,
        },
    )


@require_POST
def reenviar_activacion(request):
    email = (request.POST.get("email") or "").strip().lower()
    try:
        validate_email(email)
    except ValidationError:
        messages.error(request, "Ingresá un correo electrónico válido.")
        return redirect("web:activacion_enviada")
    request.session[SESION_ACTIVACION] = email
    _, limitado = servicios.reenviar_activacion(email)
    if limitado:
        messages.warning(
            request,
            "Ya te mandamos un enlace hace muy poco. Esperá un minuto y "
            "revisá también la carpeta de spam.",
        )
    else:
        # Mismo mensaje exista o no la cuenta (no revela correos).
        messages.success(
            request,
            "Si hay una cuenta pendiente con ese correo, te mandamos un "
            "enlace nuevo.",
        )
    return redirect("web:activacion_enviada")


@require_http_methods(["GET", "POST"])
def activar_cuenta(request, token):
    try:
        if request.method == "POST":
            usuario, activada = servicios.activar_con_token(token)
        else:
            usuario = servicios.usuario_de_token_activacion(token)
    except servicios.EnlaceActivacionInvalido as error:
        return render(
            request,
            "web/cuenta/activacion.html",
            {
                "estado": "invalido",
                "vencido": isinstance(
                    error, servicios.EnlaceActivacionVencido
                ),
                "mensaje": error.mensaje,
                "email": error.email,
            },
            status=400,
        )

    if request.method == "GET":
        if not usuario.verificacion_pendiente:
            messages.info(
                request, "Tu cuenta ya estaba activa. Iniciá sesión."
            )
            return redirect("web:ingresar")
        return render(
            request,
            "web/cuenta/activacion.html",
            {"estado": "confirmar", "usuario": usuario},
        )

    if not activada:
        messages.info(request, "Tu cuenta ya estaba activa. Iniciá sesión.")
        return redirect("web:ingresar")
    request.session.pop(SESION_ACTIVACION, None)
    login(request, usuario, backend=BACKEND_SESION)
    messages.success(
        request,
        f"¡Listo, {usuario.nombre_para_mostrar}! Activaste tu cuenta. "
        "Completá tu perfil.",
    )
    return redirect("web:perfil")
