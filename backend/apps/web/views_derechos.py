"""Derechos de la Ley 25.326 desde «Mi perfil» (RF12, CU10).

La lógica vive en ``apps.cuentas.derechos``; acá solo se arman las
respuestas.
"""
from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from apps.cuentas import derechos

FORMATOS = {
    "json": (derechos.exportar_json, "application/json", "json"),
    "csv": (derechos.exportar_csv, "application/zip", "zip"),
}


@login_required(login_url="web:ingresar")
@require_GET
def descargar_mis_datos(request):
    """Descarga de todos los datos personales (derecho de acceso)."""
    formato = request.GET.get("formato", "json")
    if formato not in FORMATOS:
        formato = "json"
    exportar, tipo, extension = FORMATOS[formato]
    respuesta = HttpResponse(exportar(request.user), content_type=tipo)
    nombre = f"estuguia-mis-datos-{timezone.localdate():%Y%m%d}.{extension}"
    respuesta["Content-Disposition"] = f'attachment; filename="{nombre}"'
    respuesta["Cache-Control"] = "no-store"
    return respuesta


@login_required(login_url="web:ingresar")
@require_POST
def eliminar_cuenta(request):
    """Baja de la cuenta con confirmación explícita (derecho de
    supresión)."""
    try:
        derechos.eliminar_cuenta(
            request.user,
            confirmacion=request.POST.get("confirmacion", ""),
            contrasena=request.POST.get("contrasena"),
        )
    except derechos.CuentaNoEliminable as error:
        messages.error(request, str(error))
        return redirect(f"{reverse('web:perfil')}#eliminar-cuenta")
    logout(request)
    messages.success(
        request,
        "Eliminamos tu cuenta y tus datos personales. ¡Gracias por haber "
        "usado ESTUGUIA!",
    )
    return redirect("web:inicio")
