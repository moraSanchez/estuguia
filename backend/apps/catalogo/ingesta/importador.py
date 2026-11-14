"""Carga de institutos, sedes y localidades desde el padrón oficial.

Reglas:

- No duplica: el instituto se identifica por su CUE y la sede por su
  CUE-anexo (decisión 03).
- No pisa datos cargados: en registros existentes solo completa campos
  vacíos. Lo cargado por el equipo o por un instituto con convenio tiene
  prioridad sobre los datos abiertos (Sección 5.2).
- Todo alta o cambio queda en ``Auditoria`` con la fuente del padrón y sin
  administradora (lo hizo un proceso automático).
- No publica nada: los institutos no tienen ``verificado_en`` hasta que
  una administradora los revise.
"""
from collections import OrderedDict
from dataclasses import dataclass, field

from django.db import transaction

from apps.trazabilidad.models import FuenteDato
from apps.trazabilidad.services import instantanea, registrar_cambios

from ..models import Instituto, Localidad, Sede
from .normalizacion import (
    clave,
    dominio_institucional,
    extraer_emails,
    formato_titulo,
    limpiar_espacios,
    limpiar_telefono,
)

PROVINCIA_CABA = "Ciudad Autónoma de Buenos Aires"
PROVINCIA_PBA = "Buenos Aires"

GESTION_POR_SECTOR = {
    "ESTATAL": Instituto.Gestion.ESTATAL,
    "PRIVADO": Instituto.Gestion.PRIVADA,
    "PRIVADA": Instituto.Gestion.PRIVADA,
}

LOCALIDAD_DESCONOCIDA = "DESCONOCIDO"


@dataclass
class ResumenImportacion:
    institutos_creados: int = 0
    institutos_completados: int = 0
    sedes_creadas: int = 0
    sedes_completadas: int = 0
    localidades_creadas: int = 0
    sin_cambios: int = 0
    avisos: list = field(default_factory=list)


class _SimulacionTerminada(Exception):
    """Se lanza para deshacer la transacción en modo simulación."""


def obtener_fuente_padron(url_o_documento, fecha_obtencion):
    """Reutiliza la fuente del padrón si ya se registró ese día."""
    fuente, _ = FuenteDato.objects.get_or_create(
        tipo=FuenteDato.Tipo.DATOS_ABIERTOS,
        url_o_documento=url_o_documento[:500],
        fecha_obtencion=fecha_obtencion,
    )
    return fuente


def _completar_vacios(instancia, valores):
    """Asigna solo los campos que están vacíos. Devuelve si cambió algo."""
    cambio = False
    for nombre, valor in valores.items():
        if valor in (None, "", {}):
            continue
        if getattr(instancia, nombre) in (None, "", {}):
            setattr(instancia, nombre, valor)
            cambio = True
    return cambio


class ImportadorPadron:
    """Importa filas ya filtradas del padrón (ver ``padron``)."""

    def __init__(self, fuente, *, inferir_web=False):
        self.fuente = fuente
        self.inferir_web = inferir_web
        self.resumen = ResumenImportacion()
        self._localidades = {}

    # -- Localidades -----------------------------------------------------
    def _localidad(self, fila):
        provincia = PROVINCIA_CABA if fila.es_caba else PROVINCIA_PBA
        partido = formato_titulo(fila.departamento) or provincia
        nombre_crudo = fila.localidad
        if not nombre_crudo or clave(nombre_crudo) == LOCALIDAD_DESCONOCIDA:
            # El padrón trae "DESCONOCIDO" en algunas sedes: se usa el
            # partido, que sí es confiable para los filtros por zona.
            nombre_crudo = fila.departamento
        nombre = formato_titulo(nombre_crudo) or partido
        llave = (clave(nombre), clave(partido), clave(provincia))
        if llave in self._localidades:
            return self._localidades[llave]
        localidad = Localidad.objects.filter(
            nombre__iexact=nombre, partido__iexact=partido,
            provincia__iexact=provincia,
        ).first()
        if localidad is None:
            localidad = Localidad.objects.create(
                nombre=nombre, partido=partido, provincia=provincia
            )
            self.resumen.localidades_creadas += 1
        self._localidades[llave] = localidad
        return localidad

    # -- Institutos ------------------------------------------------------
    def _datos_instituto(self, filas):
        # Los datos del instituto salen del anexo 00 (sede principal) si
        # está entre las filas; si no, de la primera sede.
        principal = next((f for f in filas if f.anexo == "00"), filas[0])
        emails = extraer_emails(principal.mail)
        datos = {
            "nombre": formato_titulo(principal.nombre)[:200],
            "cue": principal.cue,
            "email_contacto": emails[0] if emails else "",
            "telefono": limpiar_telefono(principal.telefono),
        }
        if self.inferir_web:
            dominio = next(
                filter(None, (dominio_institucional(e) for e in emails)),
                None,
            )
            if dominio:
                datos["sitio_web"] = f"https://{dominio}"
        return principal, datos

    def _importar_instituto(self, filas):
        principal, datos = self._datos_instituto(filas)
        gestion = GESTION_POR_SECTOR.get(clave(principal.sector))
        if gestion is None:
            self.resumen.avisos.append(
                f"CUE {principal.cue}: sector desconocido "
                f"«{principal.sector}», se omite."
            )
            return None

        instituto = Instituto.objects.filter(cue=principal.cue).first()
        if instituto is None:
            instituto = Instituto.objects.create(gestion=gestion, **datos)
            registrar_cambios(instituto, {}, admin=None, fuente=self.fuente)
            self.resumen.institutos_creados += 1
            return instituto

        anteriores = instantanea(instituto)
        if _completar_vacios(instituto, datos):
            instituto.save()
            registrar_cambios(
                instituto, anteriores, admin=None, fuente=self.fuente
            )
            self.resumen.institutos_completados += 1
        else:
            self.resumen.sin_cambios += 1
        return instituto

    # -- Sedes -----------------------------------------------------------
    def _importar_sede(self, instituto, fila):
        direccion = formato_titulo(limpiar_espacios(fila.domicilio))
        if not direccion:
            direccion = "Sin dirección en el padrón"
            self.resumen.avisos.append(
                f"CUE-anexo {fila.cueanexo}: sin domicilio en el padrón."
            )
        sede = Sede.objects.filter(cueanexo=fila.cueanexo).first()
        if sede is None:
            sede = Sede.objects.create(
                instituto=instituto,
                cueanexo=fila.cueanexo,
                direccion=direccion[:255],
                localidad=self._localidad(fila),
            )
            registrar_cambios(sede, {}, admin=None, fuente=self.fuente)
            self.resumen.sedes_creadas += 1
            return sede

        if sede.instituto_id != instituto.pk:
            self.resumen.avisos.append(
                f"CUE-anexo {fila.cueanexo}: la sede ya existe en otro "
                f"instituto ({sede.instituto}); no se modifica."
            )
            return sede
        # La dirección y la localidad son obligatorias, así que nunca
        # están vacías: no se pisan. Las coordenadas las carga el equipo.
        self.resumen.sin_cambios += 1
        return sede

    # -- Entrada ---------------------------------------------------------
    def importar(self, filas):
        por_cue = OrderedDict()
        for fila in filas:
            por_cue.setdefault(fila.cue, []).append(fila)
        for filas_instituto in por_cue.values():
            instituto = self._importar_instituto(filas_instituto)
            if instituto is None:
                continue
            for fila in filas_instituto:
                self._importar_sede(instituto, fila)
        return self.resumen


def importar_padron(filas, *, documento, fecha_obtencion, inferir_web=False,
                    simular=False):
    """Importa las filas en una transacción. Devuelve el resumen.

    ``documento`` es la URL o el nombre del archivo del padrón, que queda
    como ``FuenteDato`` de tipo datos abiertos. Con ``simular=True`` hace
    todo el proceso y deshace los cambios al final (incluida la fuente).
    """
    resumen = ResumenImportacion()
    try:
        with transaction.atomic():
            fuente = obtener_fuente_padron(documento, fecha_obtencion)
            importador = ImportadorPadron(fuente, inferir_web=inferir_web)
            resumen = importador.importar(filas)
            if simular:
                raise _SimulacionTerminada
    except _SimulacionTerminada:
        pass
    return resumen
