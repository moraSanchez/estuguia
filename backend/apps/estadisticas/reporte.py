"""Reporte del panel institucional de solo lectura (RF25, CU22, Sección
3.3).

Todo es agregado: no hay datos personales. El perfil de interesados se
muestra solo si supera el umbral mínimo, y cada grupo chico se suma a
"Otros" para que no se pueda identificar a nadie. La comparación con la
zona y el área usa carreras de otros institutos y solo se muestra si hay
al menos ``MIN_INSTITUTOS_COMPARACION`` institutos.
"""
import csv
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import timedelta

from django.db.models import Count, Q
from django.utils import timezone

from apps.catalogo.models import Carrera
from apps.cuentas.models import RangoEtario, Usuario
from apps.interacciones.models import Lead

from .models import EventoUso
from .selectors import (
    personas_favoritos_instituto,
    umbral_minimo,
    zona_de_localidad,
)

Tipo = EventoUso.Tipo
PUBLICADA = Carrera.Estado.PUBLICADA

PERIODOS = {"30": 30, "90": 90, "365": 365}
PERIODO_POR_DEFECTO = "30"
MIN_INSTITUTOS_COMPARACION = 3
SIN_DATO = "Sin dato"
OTROS = "Otros"


@dataclass
class FilaCarrera:
    carrera: Carrera
    vistas: int = 0
    favoritos: int = 0
    solicitudes: int = 0
    promedio_zona: float | None = None
    instituciones_comparadas: int = 0


@dataclass
class Reporte:
    instituto: object
    desde: object
    hasta: object
    dias: int
    agrupado_por: str  # "día" o "semana"
    serie: list = field(default_factory=list)
    totales: dict = field(default_factory=dict)
    carreras: list = field(default_factory=list)
    perfil: dict | None = None
    interesados: int = 0
    umbral: int = 0
    # Personas que hoy tienen alguna carrera publicada del instituto en
    # favoritos (el mismo número que la ficha pública).
    personas_favoritos: int = 0
    leads_por_estado: list = field(default_factory=list)


def periodo_valido(valor):
    return valor if valor in PERIODOS else PERIODO_POR_DEFECTO


# ---------------------------------------------------------------------
# Serie temporal
# ---------------------------------------------------------------------
def _inicio_de_semana(dia):
    return dia - timedelta(days=dia.weekday())


def _serie(eventos, desde, hasta, por_semana):
    por_dia = {
        fila["dia"]: fila
        for fila in eventos.values("dia").annotate(
            vistas=Count("pk", filter=Q(tipo__in=(
                Tipo.VISTA_CARRERA, Tipo.VISTA_INSTITUTO
            ))),
            favoritos=Count("pk", filter=Q(tipo=Tipo.FAVORITO)),
            solicitudes=Count(
                "pk", filter=Q(tipo=Tipo.SOLICITUD_INFORMACION)
            ),
        )
    }
    puntos = {}
    dia = desde
    while dia <= hasta:
        clave = _inicio_de_semana(dia) if por_semana else dia
        punto = puntos.setdefault(clave, {
            "fecha": clave, "vistas": 0, "favoritos": 0, "solicitudes": 0,
        })
        fila = por_dia.get(dia)
        if fila:
            for nombre in ("vistas", "favoritos", "solicitudes"):
                punto[nombre] += fila[nombre]
        dia += timedelta(days=1)
    return list(puntos.values())


# ---------------------------------------------------------------------
# Carreras y comparación con la zona
# ---------------------------------------------------------------------
def _zona_del_instituto(instituto):
    filtro = Q()
    for sede in instituto.sedes.select_related("localidad"):
        filtro |= zona_de_localidad(sede.localidad).filtro_carreras()
    return filtro


def _comparables_por_area(instituto, carreras, filtro_zona):
    """Carreras de otros institutos en la misma zona, en una consulta:
    ``{area_id: [(carrera_id, instituto_id), ...]}``."""
    areas = {c.area_id for c in carreras if c.area_id is not None}
    comparables = defaultdict(list)
    if not areas or not filtro_zona:
        return comparables
    filas = (
        Carrera.objects.filter(filtro_zona, estado=PUBLICADA,
                               area_id__in=areas)
        .exclude(instituto_id=instituto.pk)
        .values_list("area_id", "pk", "instituto_id")
        .distinct()
    )
    for area_id, pk, instituto_id in filas:
        comparables[area_id].append((pk, instituto_id))
    return comparables


def _promedio_zona(pares, vistas_por_carrera):
    """Vistas promedio de ``pares``, las carreras comparables. None si son
    de menos de MIN_INSTITUTOS_COMPARACION institutos."""
    institutos = {instituto for _, instituto in pares}
    if len(institutos) < MIN_INSTITUTOS_COMPARACION:
        return None, len(institutos)
    total = sum(vistas_por_carrera.get(pk, 0) for pk, _ in pares)
    return round(total / len(pares), 1), len(institutos)


def _carreras(instituto, desde, hasta):
    carreras = list(
        Carrera.objects.filter(instituto=instituto, estado=PUBLICADA)
        .select_related("area").order_by("nombre")
    )
    del_periodo = EventoUso.objects.filter(dia__range=(desde, hasta))
    por_carrera = {
        fila["carrera"]: fila
        for fila in del_periodo.filter(carrera__in=carreras)
        .values("carrera")
        .annotate(
            vistas=Count("pk", filter=Q(tipo=Tipo.VISTA_CARRERA)),
            favoritos=Count("pk", filter=Q(tipo=Tipo.FAVORITO)),
            solicitudes=Count(
                "pk", filter=Q(tipo=Tipo.SOLICITUD_INFORMACION)
            ),
        )
    }
    vistas_globales = dict(
        del_periodo.filter(tipo=Tipo.VISTA_CARRERA, carrera__isnull=False)
        .values("carrera").annotate(n=Count("pk"))
        .values_list("carrera", "n")
    )
    filtro_zona = _zona_del_instituto(instituto)
    comparables = _comparables_por_area(instituto, carreras, filtro_zona)
    filas = []
    for carrera in carreras:
        datos = por_carrera.get(carrera.pk, {})
        promedio, comparadas = _promedio_zona(
            comparables.get(carrera.area_id, []), vistas_globales
        )
        filas.append(FilaCarrera(
            carrera=carrera,
            vistas=datos.get("vistas", 0),
            favoritos=datos.get("favoritos", 0),
            solicitudes=datos.get("solicitudes", 0),
            promedio_zona=promedio,
            instituciones_comparadas=comparadas,
        ))
    filas.sort(key=lambda f: (-f.vistas, f.carrera.nombre))
    return filas


# ---------------------------------------------------------------------
# Perfil agregado de interesados
# ---------------------------------------------------------------------
def _agrupar_con_umbral(contador, umbral, orden=None):
    """Lista [(etiqueta, cantidad)]; los grupos chicos van a "Otros"."""
    grupos, otros = [], 0
    claves = orden or sorted(contador, key=lambda k: (-contador[k], k))
    for clave in claves:
        cantidad = contador.get(clave, 0)
        if not cantidad:
            continue
        if cantidad >= umbral:
            grupos.append((clave, cantidad))
        else:
            otros += cantidad
    if otros:
        grupos.append((OTROS, otros))
    return grupos


def _perfil(eventos, umbral):
    ids = (
        eventos.filter(usuario__isnull=False)
        .values_list("usuario", flat=True).distinct()
    )
    usuarios = list(
        Usuario.objects.filter(pk__in=ids).select_related("localidad")
    )
    if len(usuarios) < umbral:
        return None, len(usuarios)
    etiquetas_edad = dict(RangoEtario.choices)
    edades = Counter(
        etiquetas_edad.get(u.rango_etario, SIN_DATO) for u in usuarios
    )
    zonas = Counter(
        zona_de_localidad(u.localidad).nombre if u.localidad_id else SIN_DATO
        for u in usuarios
    )
    orden_edad = [etiquetas_edad[v] for v in RangoEtario.values] + [SIN_DATO]
    return {
        "edad": _agrupar_con_umbral(edades, umbral, orden_edad),
        "zona": _agrupar_con_umbral(zonas, umbral),
    }, len(usuarios)


# ---------------------------------------------------------------------
# Reporte completo
# ---------------------------------------------------------------------
def reporte_institucional(instituto, periodo=PERIODO_POR_DEFECTO, hoy=None):
    dias = PERIODOS[periodo_valido(periodo)]
    hasta = hoy or timezone.localdate()
    desde = hasta - timedelta(days=dias - 1)
    por_semana = dias > 31
    eventos = EventoUso.objects.filter(
        instituto=instituto, dia__range=(desde, hasta)
    )
    totales = eventos.aggregate(
        vistas_ficha=Count("pk", filter=Q(tipo=Tipo.VISTA_INSTITUTO)),
        vistas_carreras=Count("pk", filter=Q(tipo=Tipo.VISTA_CARRERA)),
        favoritos=Count("pk", filter=Q(tipo=Tipo.FAVORITO)),
        solicitudes=Count("pk", filter=Q(tipo=Tipo.SOLICITUD_INFORMACION)),
        visitantes=Count("visitante", distinct=True),
    )
    vistas = totales["vistas_carreras"]
    totales["conversion"] = (
        round(100 * totales["solicitudes"] / vistas, 1) if vistas else None
    )
    umbral = umbral_minimo()
    perfil, interesados = _perfil(eventos, umbral)
    leads = Lead.objects.filter(
        carrera__instituto=instituto,
        consentimiento_en__date__range=(desde, hasta),
    )
    por_estado = dict(
        leads.values("estado").annotate(n=Count("pk"))
        .values_list("estado", "n")
    )
    return Reporte(
        instituto=instituto,
        desde=desde,
        hasta=hasta,
        dias=dias,
        agrupado_por="semana" if por_semana else "día",
        serie=_serie(eventos, desde, hasta, por_semana),
        totales=totales,
        carreras=_carreras(instituto, desde, hasta),
        perfil=perfil,
        interesados=interesados,
        umbral=umbral,
        personas_favoritos=personas_favoritos_instituto(instituto),
        leads_por_estado=[
            (etiqueta, por_estado.get(valor, 0))
            for valor, etiqueta in Lead.Estado.choices
        ],
    )


def datos_graficos(reporte):
    """Datos para Chart.js (se pasan con json_script)."""
    formato = "%d/%m"
    datos = {
        "serie": {
            "etiquetas": [p["fecha"].strftime(formato) for p in reporte.serie],
            "vistas": [p["vistas"] for p in reporte.serie],
            "favoritos": [p["favoritos"] for p in reporte.serie],
            "solicitudes": [p["solicitudes"] for p in reporte.serie],
        },
        "carreras": {
            "etiquetas": [f.carrera.nombre for f in reporte.carreras[:10]],
            "vistas": [f.vistas for f in reporte.carreras[:10]],
            "promedio": [f.promedio_zona for f in reporte.carreras[:10]],
        },
    }
    if reporte.perfil:
        for clave in ("edad", "zona"):
            datos[clave] = {
                "etiquetas": [e for e, _ in reporte.perfil[clave]],
                "valores": [n for _, n in reporte.perfil[clave]],
            }
    return datos


def escribir_csv(reporte, salida):
    """Exporta el reporte en CSV (separador ";" para Excel en español)."""
    escritor = csv.writer(salida, delimiter=";")
    escritor.writerow(["Reporte ESTUGUIA", reporte.instituto.nombre])
    escritor.writerow([
        "Período", reporte.desde.isoformat(), reporte.hasta.isoformat(),
    ])
    escritor.writerow([
        "Aclaración",
        "Indicadores de interés en la plataforma, no de calidad académica.",
    ])
    escritor.writerow([])
    escritor.writerow(["Resumen"])
    t = reporte.totales
    for etiqueta, valor in (
        ("Vistas de la ficha del instituto", t["vistas_ficha"]),
        ("Vistas de fichas de carreras", t["vistas_carreras"]),
        ("Favoritos", t["favoritos"]),
        ("Personas con carreras del instituto en favoritos (total)",
         reporte.personas_favoritos),
        ("Solicitudes de información", t["solicitudes"]),
        ("Visitantes únicos por día", t["visitantes"]),
        ("Tasa de conversión (%)",
         "" if t["conversion"] is None else t["conversion"]),
    ):
        escritor.writerow([etiqueta, valor])
    escritor.writerow([])
    escritor.writerow([
        f"Evolución por {reporte.agrupado_por}", "Vistas", "Favoritos",
        "Solicitudes",
    ])
    for punto in reporte.serie:
        escritor.writerow([
            punto["fecha"].isoformat(), punto["vistas"], punto["favoritos"],
            punto["solicitudes"],
        ])
    escritor.writerow([])
    escritor.writerow([
        "Carrera", "Vistas", "Favoritos", "Solicitudes",
        "Promedio de vistas en la zona y el área",
    ])
    for fila in reporte.carreras:
        escritor.writerow([
            fila.carrera.nombre, fila.vistas, fila.favoritos,
            fila.solicitudes,
            "" if fila.promedio_zona is None else fila.promedio_zona,
        ])
    escritor.writerow([])
    escritor.writerow(["Solicitudes por estado", "Cantidad"])
    for etiqueta, cantidad in reporte.leads_por_estado:
        escritor.writerow([etiqueta, cantidad])
    escritor.writerow([])
    if reporte.perfil:
        for clave, titulo in (("edad", "Rango de edad"), ("zona", "Zona")):
            escritor.writerow([f"Interesados por {titulo.lower()}",
                               "Personas"])
            for etiqueta, cantidad in reporte.perfil[clave]:
                escritor.writerow([etiqueta, cantidad])
            escritor.writerow([])
    else:
        escritor.writerow([
            "Perfil de interesados",
            f"No se muestra: menos de {reporte.umbral} personas.",
        ])
