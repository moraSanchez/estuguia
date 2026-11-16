"""Escrituras de la app trazabilidad: registro de auditoría (RF15, RNF05).

Cada alta, modificación o baja de un dato hecha por el equipo queda en
``Auditoria`` con el valor anterior, el valor nuevo, la fuente, la
administradora y la fecha.

Uso típico::

    anteriores = instantanea_desde_db(carrera)   # antes de guardar
    carrera.save()
    registrar_cambios(carrera, anteriores, admin=usuario, fuente=fuente)
"""
import json
from datetime import date, datetime
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import Auditoria, FuenteDato

# Valor de ``Auditoria.campo`` cuando se elimina un registro completo.
CAMPO_BAJA = "(registro eliminado)"


def _serializar(campo, valor):
    """Convierte el valor de un campo en texto comparable y legible."""
    if valor is None or valor == "":
        return None
    if isinstance(valor, (dict, list)):
        if not valor:
            return None
        return json.dumps(valor, ensure_ascii=False, sort_keys=True)
    if isinstance(valor, Decimal):
        # 3 y 3.0 son el mismo dato: se normaliza a los decimales del campo.
        decimales = getattr(campo, "decimal_places", None)
        if decimales is not None:
            valor = valor.quantize(Decimal(1).scaleb(-decimales))
        return format(valor, "f")
    if isinstance(valor, datetime):
        if timezone.is_aware(valor):
            valor = timezone.localtime(valor)
        return valor.isoformat(timespec="seconds")
    if isinstance(valor, date):
        return valor.isoformat()
    return str(valor)


def instantanea(instancia):
    """Devuelve ``{campo: valor_serializado}`` de los campos concretos.

    Las claves foráneas se guardan como ``"<texto> (#<id>)"`` para que el
    registro de auditoría se pueda leer sin consultar otras tablas.
    """
    valores = {}
    for campo in instancia._meta.concrete_fields:
        if campo.primary_key:
            continue
        if campo.is_relation:
            pk = getattr(instancia, campo.attname)
            if pk is None:
                valores[campo.name] = None
            else:
                relacionado = getattr(instancia, campo.name)
                valores[campo.name] = f"{relacionado} (#{pk})"
        else:
            valor = getattr(instancia, campo.attname)
            try:
                # Mismo tipo que devuelve la base (ej. 3 -> Decimal("3")).
                valor = campo.to_python(valor)
            except ValidationError:
                pass
            valores[campo.name] = _serializar(campo, valor)
    return valores


def instantanea_desde_db(instancia):
    """Instantánea del registro tal como está guardado (antes de editarlo).

    Devuelve ``{}`` si la instancia todavía no existe en la base.
    """
    if instancia.pk is None:
        return {}
    modelo = type(instancia)
    original = modelo._default_manager.filter(pk=instancia.pk).first()
    return instantanea(original) if original is not None else {}


def _entidad(instancia):
    return instancia._meta.label


def _validar_fuente(fuente):
    if fuente is not None and not isinstance(fuente, FuenteDato):
        raise TypeError("La fuente debe ser una instancia de FuenteDato.")


def registrar_cambios(instancia, anteriores, *, admin, fuente=None):
    """Registra un ``Auditoria`` por cada campo que cambió.

    ``anteriores`` es la instantánea previa (``{}`` para un alta: en ese
    caso se registran todos los campos con valor). Devuelve la lista de
    registros creados.
    """
    _validar_fuente(fuente)
    nuevos = instantanea(instancia)
    registros = [
        Auditoria(
            entidad=_entidad(instancia),
            entidad_id=instancia.pk,
            campo=campo,
            valor_anterior=anteriores.get(campo),
            valor_nuevo=valor,
            fuente=fuente,
            admin=admin,
        )
        for campo, valor in nuevos.items()
        if anteriores.get(campo) != valor
    ]
    return Auditoria.objects.bulk_create(registros)


def registrar_baja(instancia, *, admin, fuente=None):
    """Registra la eliminación de un registro, con todos sus valores.

    Llamar **antes** de borrar la instancia (después ya no tiene ``pk``).
    """
    _validar_fuente(fuente)
    valores = {k: v for k, v in instantanea(instancia).items() if v}
    return Auditoria.objects.create(
        entidad=_entidad(instancia),
        entidad_id=instancia.pk,
        campo=CAMPO_BAJA,
        valor_anterior=json.dumps(valores, ensure_ascii=False),
        valor_nuevo=None,
        fuente=fuente,
        admin=admin,
    )


def guardar_formset_auditado(formset, *, admin, fuente_padre=None,
                             antes_de_guardar=None):
    """Guarda un formset inline registrando altas, cambios y bajas.

    La fuente de cada registro es la suya propia (si el modelo tiene
    ``fuente``) o ``fuente_padre``. ``antes_de_guardar(obj)`` permite
    completar campos que no están en el formulario.
    """
    instancias = formset.save(commit=False)
    for obj in formset.deleted_objects:
        registrar_baja(
            obj, admin=admin, fuente=_fuente_de(obj) or fuente_padre
        )
        obj.delete()
    for obj in instancias:
        if antes_de_guardar is not None:
            antes_de_guardar(obj)
        anteriores = instantanea_desde_db(obj)
        obj.save()
        registrar_cambios(
            obj, anteriores, admin=admin,
            fuente=_fuente_de(obj) or fuente_padre,
        )
    formset.save_m2m()


def _fuente_de(instancia):
    fuente = getattr(instancia, "fuente", None)
    return fuente if isinstance(fuente, FuenteDato) else None
