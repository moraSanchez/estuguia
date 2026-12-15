"""Escrituras de la app catalogo.

Las transiciones de estado de una carrera pasan siempre por estas funciones
para que queden auditadas (RF15) y para que publicar actualice la fecha de
verificación (RF05, RF14, Sección 5.3).
"""
from dataclasses import dataclass, field
from html import unescape

from django.contrib import admin as django_admin
from django.contrib.admin.utils import get_deleted_objects
from django.db import transaction
from django.utils import timezone
from django.utils.html import strip_tags

from apps.trazabilidad.services import (
    guardar_formset_auditado,
    instantanea,
    instantanea_desde_db,
    registrar_baja,
    registrar_cambios,
)

from . import selectors
from .models import Carrera


@dataclass
class ResultadoPublicacion:
    """Resultado de ``publicar_carreras``."""

    publicadas: int = 0
    # Carreras que no se publicaron porque les faltan datos (decisión 03):
    # lista de (carrera, [campos faltantes]).
    incompletas: list = field(default_factory=list)


def _cambiar_estado(carreras, *, admin, estado, verificar, filtro=None):
    actualizadas = 0
    omitidas = []
    ahora = timezone.now()
    # Se vuelve a filtrar por pk: el queryset del admin puede traer
    # DISTINCT (filtros por modalidad), incompatible con FOR UPDATE.
    ids = list(carreras.values_list("pk", flat=True))
    with transaction.atomic():
        bloqueadas = (
            Carrera.objects.filter(pk__in=ids)
            .select_related("fuente", "instituto")
            .select_for_update(of=("self",))
        )
        for carrera in bloqueadas:
            if filtro is not None:
                motivo = filtro(carrera)
                if motivo:
                    omitidas.append((carrera, motivo))
                    continue
            anteriores = instantanea(carrera)
            carrera.estado = estado
            campos = ["estado"]
            if verificar:
                carrera.verificado_en = ahora
                campos.append("verificado_en")
            carrera.save(update_fields=campos)
            registrar_cambios(
                carrera, anteriores, admin=admin, fuente=carrera.fuente
            )
            actualizadas += 1
    return actualizadas, omitidas


def publicar_carreras(carreras, *, admin):
    """Publica las carreras y las marca como verificadas en este momento.

    Si una carrera ya estaba publicada, se renueva su ``verificado_en``
    (la administradora volvió a verificar el dato en la fuente). Las
    carreras sin área, título o duración no se publican y se devuelven en
    ``ResultadoPublicacion.incompletas``.
    """
    publicadas, incompletas = _cambiar_estado(
        carreras, admin=admin, estado=Carrera.Estado.PUBLICADA,
        verificar=True,
        filtro=lambda carrera: carrera.campos_faltantes_para_publicar(),
    )
    return ResultadoPublicacion(publicadas, incompletas)


# Cuántas carreras incompletas se nombran una por una en los avisos.
MAXIMO_AVISOS_INCOMPLETAS = 5
SIN_SELECCION = "Seleccioná al menos una carrera."


def publicar_desde_panel(ids, *, admin):
    """Publica las carreras elegidas en el panel (web y app).

    Devuelve los mensajes para el equipo como ``(nivel, texto)``, con
    nivel ``exito`` o ``aviso``. Las dadas de baja se ignoran, porque el
    panel no las lista.
    """
    ids = list(ids)
    if not ids:
        return [("aviso", SIN_SELECCION)]
    resultado = publicar_carreras(
        selectors.carreras_para_revisar().filter(pk__in=ids), admin=admin
    )
    mensajes = []
    if resultado.publicadas:
        mensajes.append((
            "exito",
            f"{resultado.publicadas} carrera(s) publicada(s) y "
            "verificada(s) hoy. Ya se ven en el buscador.",
        ))
    for carrera, faltantes in resultado.incompletas[
        :MAXIMO_AVISOS_INCOMPLETAS
    ]:
        mensajes.append((
            "aviso",
            f"No se publicó «{carrera.nombre}»: falta {', '.join(faltantes)}."
            " Completalo con «Completar datos».",
        ))
    restantes = len(resultado.incompletas) - MAXIMO_AVISOS_INCOMPLETAS
    if restantes > 0:
        mensajes.append((
            "aviso",
            f"Y {restantes} carrera(s) más sin publicar por falta de datos.",
        ))
    return mensajes


def dar_de_baja_carreras(carreras, *, admin):
    """Da de baja las carreras (dejan de mostrarse, no se borran).

    Devuelve la cantidad de carreras dadas de baja.
    """
    actualizadas, _ = _cambiar_estado(
        carreras.exclude(estado=Carrera.Estado.DADA_DE_BAJA),
        admin=admin, estado=Carrera.Estado.DADA_DE_BAJA, verificar=False,
    )
    return actualizadas


def guardar_desde_editor(form, *, admin, ofertas=None, periodos=None):
    """Guarda lo cargado en el editor del panel (web y app).

    ``form`` es un ``CarreraEditorForm`` ya validado; si pide publicar, la
    carrera también se publica y se verifica. ``ofertas`` y ``periodos``
    son sus formsets, también validados; sin ellos no se tocan. Es una
    sola operación y cada cambio queda auditado (RF15). Devuelve el
    mensaje para el equipo.
    """
    with transaction.atomic():
        carrera = form.save(commit=False)
        fuente_nueva = form.nueva_fuente()
        if fuente_nueva is not None:
            fuente_nueva.save()
            carrera.fuente = fuente_nueva
        anteriores = instantanea_desde_db(carrera)
        carrera.save()
        registrar_cambios(
            carrera, anteriores, admin=admin, fuente=carrera.fuente
        )
        if ofertas is not None:
            guardar_formset_auditado(
                ofertas, admin=admin, fuente_padre=carrera.fuente
            )
        if periodos is not None:
            def completar_fuente(periodo):
                if periodo.fuente_id is None:
                    periodo.fuente = carrera.fuente

            guardar_formset_auditado(
                periodos, admin=admin, fuente_padre=carrera.fuente,
                antes_de_guardar=completar_fuente,
            )
        if not form.quiere_publicar:
            return "Cambios guardados y auditados."
        ya_publicada = carrera.estado == Carrera.Estado.PUBLICADA
        publicar_carreras(
            Carrera.objects.filter(pk=carrera.pk), admin=admin
        )
    if ya_publicada:
        return f"«{carrera.nombre}» guardada y verificada hoy."
    return (
        f"«{carrera.nombre}» guardada, publicada y verificada hoy. "
        "Ya se ve en el buscador."
    )


def dar_de_baja_desde_editor(carrera, *, admin):
    """Da de baja una carrera desde el editor. Devuelve el mensaje."""
    dar_de_baja_carreras(
        Carrera.objects.filter(pk=carrera.pk), admin=admin
    )
    return f"«{carrera.nombre}» quedó dada de baja: ya no se muestra."


# ---------------------------------------------------------------------
# Institutos y convenios desde la app
# ---------------------------------------------------------------------
def guardar_instituto(form, *, admin, sedes=None):
    """Guarda un instituto y sus sedes (alta o cambio) con auditoría.

    ``form`` es un ``InstitutoEditorForm`` validado y ``sedes``, su
    formset. Todo queda registrado con la fuente indicada (RF14, RF15).
    """
    with transaction.atomic():
        fuente = form.nueva_fuente()
        if fuente is not None:
            fuente.save()
        else:
            fuente = form.cleaned_data["fuente"]
        instituto = _guardar_auditado(form, admin=admin, fuente=fuente)
        if sedes is not None:
            guardar_formset_auditado(sedes, admin=admin, fuente_padre=fuente)
    return instituto


def guardar_convenio(form, *, admin):
    """Guarda un convenio (alta o cambio) con auditoría (RF19)."""
    with transaction.atomic():
        return _guardar_auditado(form, admin=admin)


def _guardar_auditado(form, *, admin, fuente=None):
    registro = form.save(commit=False)
    anteriores = instantanea_desde_db(registro)
    registro.save()
    registrar_cambios(registro, anteriores, admin=admin, fuente=fuente)
    return registro


@dataclass
class BorradoPrevisto:
    """Qué se borra con un registro, o por qué no se puede."""

    # [(nombre en plural, cantidad)], con el propio registro.
    detalle: list
    # Vacío si se puede borrar.
    motivo: str


def borrado_previsto(registro, request):
    """La comprobación del Django Admin antes de borrar.

    ``request`` aporta el usuario: el admin no deja borrar en cadena lo
    que esa cuenta no puede borrar (ni las sedes ni los leads, que no se
    borran desde el panel).
    """
    _, cantidades, sin_permiso, protegidos = get_deleted_objects(
        [registro], request, django_admin.site
    )
    motivo = ""
    if protegidos:
        textos = [unescape(strip_tags(str(p))) for p in protegidos[:3]]
        motivo = (
            "No se puede borrar porque tiene registros asociados: "
            f"{'; '.join(textos)}."
        )
    elif sin_permiso:
        tipos = ", ".join(sorted(str(tipo) for tipo in sin_permiso))
        motivo = (
            "No se puede borrar: también habría que borrar registros que el "
            f"panel no permite borrar ({tipos})."
        )
    return BorradoPrevisto(
        [(str(nombre), total) for nombre, total in cantidades.items()],
        motivo,
    )


def borrar_registro(registro, request):
    """Borra un instituto o un convenio si el admin lo permitiría.

    Devuelve el motivo si no se pudo, o "" si se borró.
    """
    with transaction.atomic():
        motivo = borrado_previsto(registro, request).motivo
        if not motivo:
            registrar_baja(registro, admin=request.user)
            registro.delete()
    return motivo
