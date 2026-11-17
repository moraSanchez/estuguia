"""Carga manual verificada de institutos, carreras y convenios.

Para datos que una administradora relevó a mano de los sitios oficiales
(Sección 5.3): actualiza el instituto, crea o corrige sus carreras y
ofertas, crea el convenio y publica. Todo pasa por la auditoría (RF15) con
la fuente de cada dato y queda a nombre de la administradora indicada.

Es idempotente: correrla dos veces no duplica nada y la segunda vez solo
renueva la fecha de verificación.
"""
from dataclasses import dataclass, field

from django.db import transaction
from django.utils import timezone

from apps.trazabilidad.models import FuenteDato
from apps.trazabilidad.services import instantanea_desde_db, registrar_cambios

from .. import services
from ..models import AreaEstudio, Carrera, Convenio, Instituto, OfertaSede

CAMPOS_INSTITUTO = ("nombre", "sitio_web", "email_contacto", "telefono")
CAMPOS_CARRERA = ("nombre", "titulo", "duracion_anios", "requisitos")


@dataclass
class Resumen:
    instituto: str
    publicadas: list = field(default_factory=list)
    dadas_de_baja: int = 0
    convenio_creado: bool = False
    incompletas: list = field(default_factory=list)


def _fuente(tipo, documento, hoy):
    fuente, _ = FuenteDato.objects.get_or_create(
        tipo=tipo, url_o_documento=documento, fecha_obtencion=hoy
    )
    return fuente


def _guardar_auditado(instancia, valores, *, admin, fuente):
    anteriores = instantanea_desde_db(instancia)
    for campo, valor in valores.items():
        setattr(instancia, campo, valor)
    instancia.full_clean()
    instancia.save()
    registrar_cambios(instancia, anteriores, admin=admin, fuente=fuente)
    return instancia


def _carrera_existente(instituto, datos):
    if datos.get("reusar_pk"):
        return Carrera.objects.get(pk=datos["reusar_pk"], instituto=instituto)
    return Carrera.objects.filter(
        instituto=instituto, nombre__iexact=datos["nombre"]
    ).first()


def cargar_instituto(datos, *, admin):
    """Carga un instituto según ``datos`` (ver ``datos_piloto``)."""
    hoy = timezone.localdate()
    ahora = timezone.now()
    with transaction.atomic():
        instituto = Instituto.objects.select_for_update().get(cue=datos["cue"])
        resumen = Resumen(instituto=datos["instituto"]["nombre"])

        fuente_instituto = _fuente(
            FuenteDato.Tipo.SITIO_WEB_OFICIAL, datos["fuente_contacto"], hoy
        )
        _guardar_auditado(
            instituto,
            {
                **{c: datos["instituto"][c] for c in CAMPOS_INSTITUTO},
                "convenio_activo": True,
                "verificado_en": ahora,
            },
            admin=admin, fuente=fuente_instituto,
        )
        sede = instituto.sedes.get(
            direccion__icontains=datos["sede_contiene"]
        )

        convenio = datos["convenio"]
        existente = Convenio.objects.filter(
            instituto=instituto, tipo=convenio["tipo"],
            estado=Convenio.Estado.VIGENTE,
        ).first()
        if existente is None:
            _guardar_auditado(
                Convenio(instituto=instituto),
                {
                    "tipo": convenio["tipo"],
                    "email_contacto": convenio["email_contacto"],
                    "fecha_inicio": hoy,
                    "estado": Convenio.Estado.VIGENTE,
                },
                admin=admin,
                fuente=_fuente(
                    FuenteDato.Tipo.OTRO_CANAL_OFICIAL,
                    convenio["documento"], hoy,
                ),
            )
            resumen.convenio_creado = True

        cargadas = []
        for dato in datos["carreras"]:
            fuente = _fuente(
                FuenteDato.Tipo.SITIO_WEB_OFICIAL, dato["fuente"], hoy
            )
            carrera = _carrera_existente(instituto, dato) or Carrera(
                instituto=instituto
            )
            _guardar_auditado(
                carrera,
                {
                    **{c: dato.get(c, "") for c in CAMPOS_CARRERA},
                    "area": AreaEstudio.objects.get(nombre=dato["area"]),
                    "fuente": fuente,
                },
                admin=admin, fuente=fuente,
            )
            oferta = OfertaSede.objects.filter(
                carrera=carrera, sede=sede
            ).first() or OfertaSede(carrera=carrera, sede=sede)
            _guardar_auditado(
                oferta,
                {"modalidad": dato["modalidad"], "turnos": dato["turnos"]},
                admin=admin, fuente=fuente,
            )
            cargadas.append(carrera.pk)

        bajas = Carrera.objects.filter(
            instituto=instituto, pk__in=datos.get("dar_de_baja", ())
        ).exclude(estado=Carrera.Estado.DADA_DE_BAJA)
        resumen.dadas_de_baja = services.dar_de_baja_carreras(
            bajas, admin=admin
        )

        resultado = services.publicar_carreras(
            Carrera.objects.filter(pk__in=cargadas), admin=admin
        )
        resumen.incompletas = resultado.incompletas
        if resultado.incompletas:
            # No se publica a medias: se revierte el instituto entero.
            transaction.set_rollback(True)
            return resumen
        resumen.publicadas = list(
            Carrera.objects.filter(pk__in=cargadas)
            .order_by("nombre").values_list("nombre", flat=True)
        )
    return resumen
