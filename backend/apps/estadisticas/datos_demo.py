"""Datos de ejemplo para mostrar el panel institucional en una demo.

Todo lo que se crea acá queda identificado para poder borrarlo:
- cuentas de estudiantes ficticias ``…@demo.estuguia.com.ar``, inactivas
  y sin contraseña (no pueden ingresar);
- eventos con huella de visitante que empieza con ``demo:``.

Solo se cargan si el instituto no tiene actividad real registrada.
"""
import random
from datetime import datetime, time, timedelta

from django.db import transaction
from django.utils import timezone

from apps.catalogo.models import Carrera, Localidad
from apps.cuentas.models import RangoEtario, Usuario
from apps.interacciones.models import Favorito, Lead

from .models import EventoUso

DOMINIO_DEMO = "demo.estuguia.com.ar"
PREFIJO_VISITANTE = "demo:"
DIAS = 30
CANTIDAD_ESTUDIANTES = 24
Tipo = EventoUso.Tipo


def tiene_datos_demo(instituto):
    return EventoUso.objects.filter(
        instituto=instituto, visitante__startswith=PREFIJO_VISITANTE
    ).exists()


def tiene_actividad_real(instituto):
    return EventoUso.objects.filter(instituto=instituto).exclude(
        visitante__startswith=PREFIJO_VISITANTE
    ).exists()


def _estudiantes_demo(azar, localidades):
    """24 estudiantes ficticios: dos rangos de edad y dos zonas con al
    menos 10 personas (superan el umbral), y algunos en "Otros"."""
    edades = (
        [RangoEtario.DE_18_A_20] * 10 + [RangoEtario.DE_21_A_24] * 10
        + [RangoEtario.DE_25_A_29] * 2 + [RangoEtario.DE_30_A_39] * 2
    )
    estudiantes = []
    for i in range(CANTIDAD_ESTUDIANTES):
        email = f"estudiante{i + 1:02d}@{DOMINIO_DEMO}"
        usuario, _ = Usuario.objects.get_or_create(
            email=email,
            defaults={
                "nombre": f"Estudiante demo {i + 1:02d}",
                "rol": Usuario.Rol.ESTUDIANTE,
                "declara_mayor_18": True,
                "is_active": False,
            },
        )
        usuario.set_unusable_password()
        usuario.rango_etario = edades[i]
        usuario.localidad = localidades[0] if i < 14 else (
            localidades[1] if i < 22 else localidades[-1]
        )
        usuario.save()
        estudiantes.append(usuario)
    azar.shuffle(estudiantes)
    return estudiantes


def _localidades(instituto):
    """La localidad de la sede y otras dos para variar la zona."""
    propias = list(
        Localidad.objects.filter(sedes__instituto=instituto).distinct()[:1]
    )
    otras = list(
        Localidad.objects.exclude(pk__in=[p.pk for p in propias])
        .order_by("provincia", "partido")[:2]
    )
    todas = (propias + otras) or [None]
    while len(todas) < 3:
        todas.append(todas[-1])
    return todas


@transaction.atomic
def cargar_datos_demo(instituto, semilla=2026):
    """Carga 30 días de vistas, favoritos y solicitudes de ejemplo.

    Devuelve un resumen con las cantidades creadas.
    """
    azar = random.Random(semilla)
    hoy = timezone.localdate()
    carreras = list(
        Carrera.objects.filter(instituto=instituto).order_by(
            "-estado", "nombre"
        )
    )
    estudiantes = _estudiantes_demo(azar, _localidades(instituto))
    eventos = []

    def evento(tipo, dia, visitante, carrera=None, usuario=None):
        eventos.append(EventoUso(
            tipo=tipo, carrera=carrera, instituto=instituto,
            usuario=usuario, visitante=f"{PREFIJO_VISITANTE}{visitante}",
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
        # Visitas de estudiantes con cuenta (alimentan el perfil).
        for usuario in azar.sample(estudiantes, 6):
            if carreras:
                evento(Tipo.VISTA_CARRERA, dia, f"u{usuario.pk}",
                       carrera=azar.choice(carreras), usuario=usuario)

    favoritos = leads = 0
    for i, usuario in enumerate(estudiantes):
        if not carreras:
            break
        carrera = carreras[0] if i % 3 else carreras[-1]
        dia = hoy - timedelta(days=azar.randint(0, DIAS - 1))
        _, creado = Favorito.objects.get_or_create(
            usuario=usuario, carrera=carrera
        )
        if creado:
            favoritos += 1
            evento(Tipo.FAVORITO, dia, f"u{usuario.pk}", carrera, usuario)
        if i % 4 == 0:
            Lead.objects.create(
                usuario=usuario, carrera=carrera,
                estado=(Lead.Estado.ENVIADO if i % 8 == 0
                        else Lead.Estado.PENDIENTE),
            )
            leads += 1
            evento(Tipo.SOLICITUD_INFORMACION, dia, f"u{usuario.pk}",
                   carrera, usuario)

    EventoUso.objects.bulk_create(eventos, ignore_conflicts=True)
    return {
        "eventos": len(eventos),
        "estudiantes": len(estudiantes),
        "favoritos": favoritos,
        "solicitudes": leads,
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
