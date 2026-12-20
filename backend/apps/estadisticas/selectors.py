"""Indicadores de popularidad para estudiantes (RF13, Sección 3.3).

Todo indicador se calcula sobre datos agregados y se muestra solo si
supera ``ESTADISTICAS_UMBRAL_MINIMO`` personas distintas (por defecto 10),
para que no se pueda identificar a nadie y para que unas pocas cuentas no
manipulen los resultados. Los indicadores reflejan interés, no calidad.
"""
from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.db.models import Count, F, Q
from django.utils import timezone

from apps.catalogo.cache import datos_publicos, listas_formulario
from apps.catalogo.models import Carrera
from apps.interacciones.models import Favorito

from .models import EventoUso

Tipo = EventoUso.Tipo
PUBLICADA = Carrera.Estado.PUBLICADA

UMBRAL_POR_DEFECTO = 10
DIAS_SEMANA = 7
# Carreras que se guardan en la caché de cada ranking; cada pantalla
# muestra las primeras. Es el máximo de ``limite``.
TOPE_RANKING = 50
TIPOS_INTERES = (
    Tipo.VISTA_CARRERA, Tipo.FAVORITO, Tipo.SOLICITUD_INFORMACION,
)
NOMBRES_CABA = ("CABA", "Ciudad Autónoma de Buenos Aires")


def umbral_minimo():
    return max(
        1,
        int(getattr(settings, "ESTADISTICAS_UMBRAL_MINIMO",
                    UMBRAL_POR_DEFECTO)),
    )


def supera_umbral(cantidad):
    return cantidad >= umbral_minimo()


def si_supera_umbral(cantidad):
    """La cantidad, o None si no alcanza para mostrarse."""
    return cantidad if supera_umbral(cantidad) else None


@dataclass(frozen=True)
class Zona:
    """Zona para las tendencias: CABA, un partido del GBA o todo."""

    nombre: str
    provincias: tuple = ()
    partido: str = ""

    def filtro_carreras(self):
        if self.partido:
            return Q(ofertas__sede__localidad__partido__iexact=self.partido)
        if self.provincias:
            filtro = Q()
            for provincia in self.provincias:
                filtro |= Q(
                    ofertas__sede__localidad__provincia__iexact=provincia
                )
            return filtro
        return Q()


TODA_LA_ZONA = Zona(nombre="CABA y GBA")
CABA = Zona(nombre="CABA", provincias=NOMBRES_CABA)


def zona_de_localidad(localidad):
    if localidad is None:
        return TODA_LA_ZONA
    if localidad.provincia in NOMBRES_CABA:
        return CABA
    return Zona(nombre=localidad.partido, partido=localidad.partido)


def zona_para(request, provincias_elegidas=()):
    """Zona del usuario (su localidad del perfil) o la filtrada en la
    búsqueda; si no hay ninguna, todo CABA y GBA."""
    usuario = getattr(request, "user", None)
    if usuario is not None and usuario.is_authenticated and getattr(
        usuario, "localidad_id", None
    ):
        # En caché por localidad: la zona no depende de la persona.
        return listas_formulario(
            ("zona", usuario.localidad_id),
            lambda: zona_de_localidad(usuario.localidad),
        )
    elegidas = [p for p in provincias_elegidas if p]
    if len(elegidas) == 1:
        if elegidas[0] == "CABA":
            return CABA
        return Zona(nombre="GBA", provincias=(elegidas[0],))
    return TODA_LA_ZONA


def _desde(dias):
    return timezone.localdate() - timedelta(days=dias - 1)


# ---------------------------------------------------------------------
# Más guardadas esta semana
# ---------------------------------------------------------------------
def mas_guardadas_semana(limite=6):
    """Carreras publicadas que más personas guardaron en los últimos 7
    días (favoritos vigentes), solo si superan el umbral."""
    carreras = datos_publicos("mas_guardadas", _ranking_guardadas)[:limite]
    return sorted(carreras, key=lambda c: (-c.guardadas_semana, c.nombre))


def _en_orden(puntos, atributo):
    """Las carreras de ``{id: puntos}`` en ese orden, con los puntos en
    ``atributo``."""
    carreras = Carrera.objects.filter(pk__in=puntos).select_related(
        "instituto", "area"
    )
    por_id = {carrera.pk: carrera for carrera in carreras}
    for pk, carrera in por_id.items():
        setattr(carrera, atributo, puntos[pk])
    return [por_id[pk] for pk in puntos if pk in por_id]


def _ranking_guardadas():
    desde = timezone.now() - timedelta(days=DIAS_SEMANA)
    ranking = (
        Favorito.objects.filter(fecha__gte=desde, carrera__estado=PUBLICADA)
        .values("carrera")
        .annotate(personas=Count("usuario", distinct=True))
        .filter(personas__gte=umbral_minimo())
        .order_by("-personas", "carrera")[:TOPE_RANKING]
    )
    return _en_orden(
        {fila["carrera"]: fila["personas"] for fila in ranking},
        "guardadas_semana",
    )


# ---------------------------------------------------------------------
# En tendencia en tu zona
# ---------------------------------------------------------------------
def en_tendencia(zona=TODA_LA_ZONA, limite=6):
    """Carreras con más interés en los últimos 7 días en la zona.

    Puntaje: vistas únicas + 3 × favoritos + 5 × solicitudes. Solo entran
    las que superan el umbral de personas distintas.
    """
    carreras = datos_publicos(
        ("en_tendencia", zona), lambda: _ranking_tendencia(zona)
    )[:limite]
    return sorted(carreras, key=lambda c: (-c.puntaje_tendencia, c.nombre))


def _ranking_tendencia(zona):
    eventos = EventoUso.objects.filter(
        tipo__in=TIPOS_INTERES, dia__gte=_desde(DIAS_SEMANA),
        carrera__estado=PUBLICADA,
    )
    filtro_zona = zona.filtro_carreras()
    if filtro_zona:
        ids_zona = Carrera.objects.filter(
            filtro_zona, estado=PUBLICADA
        ).values("pk")
        eventos = eventos.filter(carrera__in=ids_zona)
    ranking = (
        eventos.values("carrera")
        .annotate(
            personas=Count("visitante", distinct=True),
            vistas=Count("pk", filter=Q(tipo=Tipo.VISTA_CARRERA)),
            favoritos=Count("pk", filter=Q(tipo=Tipo.FAVORITO)),
            solicitudes=Count(
                "pk", filter=Q(tipo=Tipo.SOLICITUD_INFORMACION)
            ),
        )
        .filter(personas__gte=umbral_minimo())
        .annotate(
            puntaje=F("vistas") + 3 * F("favoritos") + 5 * F("solicitudes")
        )
        .order_by("-puntaje", "carrera")[:TOPE_RANKING]
    )
    return _en_orden(
        {fila["carrera"]: fila["puntaje"] for fila in ranking},
        "puntaje_tendencia",
    )


def insignias(carreras, zona=TODA_LA_ZONA):
    """Marca cada carrera con ``insignia_guardada`` e
    ``insignia_tendencia`` (bool) para las tarjetas del buscador."""
    guardadas = {c.pk for c in mas_guardadas_semana(TOPE_RANKING)}
    tendencia = {c.pk for c in en_tendencia(zona, TOPE_RANKING)}
    for carrera in carreras:
        carrera.insignia_guardada = carrera.pk in guardadas
        carrera.insignia_tendencia = carrera.pk in tendencia
    return carreras


# ---------------------------------------------------------------------
# Indicador de interés de la ficha
# ---------------------------------------------------------------------
def interes_carrera(carrera):
    """Personas que guardaron la carrera, o None si no supera el umbral."""
    return si_supera_umbral(
        Favorito.objects.filter(carrera=carrera).count()
    )


def personas_favoritos_instituto(instituto):
    """Personas que guardaron alguna carrera publicada del instituto.

    Total sin umbral, contando cada persona una vez y sin datos
    personales. Lo usan la ficha pública y el panel del instituto.
    """
    return (
        Favorito.objects.filter(
            carrera__instituto=instituto, carrera__estado=PUBLICADA
        )
        .values("usuario").distinct().count()
    )


def interes_instituto(instituto):
    """Como ``personas_favoritos_instituto``, o None si no supera el
    umbral (lo usa la API de la app)."""
    return si_supera_umbral(personas_favoritos_instituto(instituto))
