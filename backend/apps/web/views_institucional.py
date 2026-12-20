"""Panel institucional de solo lectura (RF25, CU22, Sección 3.3).

- Solo el lector institucional (cuenta nominal con ``AccesoInstitucional``
  activo) entra, y ve únicamente el panel de su instituto, en
  /panel/instituto/. El equipo de ESTUGUIA no tiene vista previa: las
  solicitudes se auditan desde el admin.

Todas las vistas son GET: el panel no modifica datos.
"""
import io
from functools import wraps

from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.text import slugify
from django.views.decorators.http import require_safe

from apps.cuentas.models import Usuario
from apps.estadisticas import reporte as reporte_institucional
from apps.estadisticas.models import AccesoInstitucional
from apps.interacciones import services as interacciones

from .context_processors import es_equipo


def instituto_del_lector(usuario):
    """Instituto que puede ver un lector institucional, o None."""
    if not usuario.is_authenticated or (
        usuario.rol != Usuario.Rol.LECTOR_INSTITUCIONAL
    ):
        return None
    acceso = (
        AccesoInstitucional.objects.filter(usuario=usuario, activo=True)
        .select_related("instituto").first()
    )
    return acceso.instituto if acceso else None


def acceso_panel_institucional(vista):
    """Solo cuentas de instituto con un acceso activo a su institución.

    El equipo de ESTUGUIA no entra (audita desde el admin): se lo manda a
    su panel. Llama a ``vista(request, instituto)``.
    """

    @wraps(vista)
    def envoltura(request):
        instituto = instituto_del_lector(request.user)
        if instituto is None:
            return _sin_acceso_institucional(request)
        return vista(request, instituto)

    return require_safe(envoltura)


def _sin_acceso_institucional(request):
    """Respuesta para quien no puede usar el panel del instituto: sin
    sesión, del equipo o sin un acceso activo."""
    if not request.user.is_authenticated:
        return redirect_to_login(
            request.get_full_path(), reverse("web:ingresar")
        )
    if es_equipo(request.user):
        messages.info(
            request,
            "El panel institucional es solo para las cuentas de los "
            "institutos. Las solicitudes se auditan desde el admin.",
        )
        return redirect("web:panel")
    messages.error(
        request, "Esa sección es solo para institutos con convenio."
    )
    return redirect("web:inicio")


@acceso_panel_institucional
def panel_instituto(request, instituto):
    periodo = reporte_institucional.periodo_valido(
        request.GET.get("periodo", "")
    )
    reporte = reporte_institucional.reporte_institucional(
        instituto, periodo
    )
    exportar = reverse("web:panel_instituto_exportar")
    pendientes = interacciones.consultas_pendientes_del_instituto(instituto)
    return render(
        request,
        "web/panel_instituto.html",
        {
            "reporte": reporte,
            "graficos": reporte_institucional.datos_graficos(reporte),
            "periodo": periodo,
            "periodos": [
                ("30", "Últimos 30 días"),
                ("90", "Últimos 90 días"),
                ("365", "Último año"),
            ],
            "url_exportar": f"{exportar}?periodo={periodo}",
            "consultas_pendientes": pendientes,
            # Para la barra superior: así no las vuelve a contar.
            "consultas_pendientes_instituto": pendientes,
        },
    )


@acceso_panel_institucional
def exportar_csv(request, instituto):
    periodo = reporte_institucional.periodo_valido(
        request.GET.get("periodo", "")
    )
    reporte = reporte_institucional.reporte_institucional(
        instituto, periodo
    )
    salida = io.StringIO()
    reporte_institucional.escribir_csv(reporte, salida)
    nombre = (
        f"estuguia-{slugify(instituto.nombre)[:40] or instituto.pk}-"
        f"{reporte.desde:%Y%m%d}-{reporte.hasta:%Y%m%d}.csv"
    )
    # BOM: Excel abre el archivo con las tildes bien.
    respuesta = HttpResponse(
        "﻿" + salida.getvalue(), content_type="text/csv; charset=utf-8"
    )
    respuesta["Content-Disposition"] = f'attachment; filename="{nombre}"'
    return respuesta
