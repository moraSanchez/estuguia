"""Datos de ejemplo para mostrar el panel institucional en una demo.

Solo se crean visitas anónimas, identificadas para poder borrarlas con una
huella de visitante que empieza con ``demo:``. No se crean usuarios,
favoritos ni consultas. ``quitar_datos_demo`` también borra las cuentas
ficticias ``…@demo.estuguia.com.ar`` que cargaban las versiones anteriores.

Solo se cargan si el instituto no tiene actividad real registrada.
"""
import random
from datetime import datetime, time, timedelta

from django.db import transaction
from django.utils import timezone

from apps.catalogo.models import Carrera
from apps.cuentas.models import Usuario
from apps.interacciones.models import Lead

from .models import EventoUso

DOMINIO_DEMO = "demo.estuguia.com.ar"
PREFIJO_VISITANTE = "demo:"
DIAS = 30
Tipo = EventoUso.Tipo


def tiene_datos_demo(instituto):
    return EventoUso.objects.filter(
        instituto=instituto, visitante__startswith=PREFIJO_VISITANTE
    ).exists()


def tiene_actividad_real(instituto):
    return EventoUso.objects.filter(instituto=instituto).exclude(
        visitante__startswith=PREFIJO_VISITANTE
    ).exists()


@transaction.atomic
def cargar_datos_demo(instituto, semilla=2026):
    """Carga 30 días de visitas anónimas de ejemplo.

    Devuelve un resumen con las cantidades creadas.
    """
    azar = random.Random(semilla)
    hoy = timezone.localdate()
    carreras = list(
        Carrera.objects.filter(instituto=instituto).order_by(
            "-estado", "nombre"
        )
    )
    eventos = []

    def evento(tipo, dia, visitante, carrera=None):
        eventos.append(EventoUso(
            tipo=tipo, carrera=carrera, instituto=instituto,
            visitante=f"{PREFIJO_VISITANTE}{visitante}",
            dia=dia,
            fecha=timezone.make_aware(datetime.combine(dia, time(0)))
            + timedelta(hours=azar.randint(8, 22)),
        ))

    for atras in range(DIAS - 1, -1, -1):
        dia = hoy - timedelta(days=atras)
        # Más interés hacia el final del período (cerca de inscripciones).
        intensidad = 1 + (DIAS - atras) / DIAS
        for n in range(int(azar.randint(4, 9) * intensidad)):
            evento(Tipo.VISTA_INSTITUTO, dia, f"anon-{dia}-i{n}")
        for indice, carrera in enumerate(carreras):
            peso = 1.0 if indice == 0 else 0.6
            for n in range(int(azar.randint(6, 14) * intensidad * peso)):
                evento(Tipo.VISTA_CARRERA, dia,
                       f"anon-{dia}-c{carrera.pk}-{n}", carrera=carrera)

    EventoUso.objects.bulk_create(eventos, ignore_conflicts=True)
    return {
        "eventos": len(eventos),
        "carreras": len(carreras),
    }


@transaction.atomic
def quitar_datos_demo(instituto=None):
    """Borra los eventos de ejemplo y las cuentas ficticias (con sus
    favoritos y solicitudes). Devuelve la cantidad de eventos borrados."""
    eventos = EventoUso.objects.filter(visitante__startswith=PREFIJO_VISITANTE)
    if instituto is not None:
        eventos = eventos.filter(instituto=instituto)
    borrados, _ = eventos.delete()
    if not EventoUso.objects.filter(
        visitante__startswith=PREFIJO_VISITANTE
    ).exists():
        demo = Usuario.objects.filter(email__endswith=f"@{DOMINIO_DEMO}")
        Lead.objects.filter(usuario__in=demo).delete()
        demo.delete()
    return borrados
