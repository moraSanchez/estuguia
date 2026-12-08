"""Panel institucional de solo lectura (RF25, CU22, Sección 3.3).

- Lector institucional (cuenta nominal con ``AccesoInstitucional``
  activo): ve solo el panel de su instituto, en /panel/instituto/.
- Equipo de ESTUGUIA: elige un instituto y ve el mismo panel en modo
  vista previa, en /panel/instituto/<id>/.

Todas las vistas son GET: el panel no modifica datos.
"""
import io
from functools import wraps

from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.db.models import Count, Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.text import slugify
from django.views.decorators.http import require_safe

from apps.catalogo.models import Carrera, Convenio, Instituto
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
    """Resuelve el instituto y controla el acceso de solo lectura.

    Llama a ``vista(request, instituto, vista_previa)``.
    """

    @wraps(vista)
    def envoltura(request, pk=None):
        if not request.user.is_authenticated:
            return redirect_to_login(
                request.get_full_path(), reverse("web:ingresar")
            )
        if es_equipo(request.user):
            if pk is None:
                return _elegir_instituto(request)
            instituto = get_object_or_404(Instituto, pk=pk)
            return vista(request, instituto, True)
        instituto = instituto_del_lector(request.user)
        if instituto is None:
            messages.error(
                request, "Esa sección es solo para institutos con convenio."
            )
            return redirect("web:inicio")
        if pk is not None and pk != instituto.pk:
            raise Http404("Solo podés ver el panel de tu instituto.")
        return vista(request, instituto, False)

    return require_safe(envoltura)


def _elegir_instituto(request):
    """Equipo: lista de institutos para la vista previa del panel."""
    vigentes = Q(convenios__estado=Convenio.Estado.VIGENTE)
    institutos = (
        Instituto.objects.annotate(
            publicadas=Count(
                "carreras",
                filter=Q(carreras__estado=Carrera.Estado.PUBLICADA),
                distinct=True,
            ),
            convenios_vigentes=Count("convenios", filter=vigentes,
                                     distinct=True),
            lectores=Count(
                "accesos_institucionales",
                filter=Q(accesos_institucionales__activo=True),
                distinct=True,
            ),
        )
        .filter(publicadas__gt=0)
        .order_by("-convenios_vigentes", "nombre")
    )
    texto = request.GET.get("q", "").strip()
    if texto:
        institutos = institutos.filter(nombre__icontains=texto)
    return render(
        request,
        "web/panel_instituto_elegir.html",
        {"institutos": institutos[:100], "q": texto},
    )


@acceso_panel_institucional
def panel_instituto(request, instituto, vista_previa):
    periodo = reporte_institucional.periodo_valido(
        request.GET.get("periodo", "")
    )
    reporte = reporte_institucional.reporte_institucional(
        instituto, periodo
    )
    if vista_previa:
        exportar = reverse(
            "web:panel_instituto_exportar_equipo", args=[instituto.pk]
        )
    else:
        exportar = reverse("web:panel_instituto_exportar")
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
            "vista_previa": vista_previa,
            "url_exportar": f"{exportar}?periodo={periodo}",
            "min_institutos": reporte_institucional.MIN_INSTITUTOS_COMPARACION,
            "consultas_pendientes": (
                interacciones.consultas_pendientes_del_instituto(instituto)
            ),
        },
    )


@acceso_panel_institucional
def exportar_csv(request, instituto, vista_previa):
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
