"""Derechos de las personas usuarias (Ley 25.326, RF12, CU09, CU10).

- Acceso: ``datos_personales`` reúne todo lo que ESTUGUIA guarda de la
  persona; ``exportar_json`` y ``exportar_csv`` lo arman para descargar.
- Supresión: ``eliminar_cuenta`` borra la cuenta con sus datos. Antes
  revoca las solicitudes de información, así los institutos que ya
  recibieron los datos reciben el pedido de dejar de usarlos.

Qué queda después de la baja: los eventos de uso pierden el vínculo con
la cuenta (``usuario`` pasa a NULL) y conservan solo una huella HMAC, así
los indicadores agregados siguen siendo correctos sin identificar a nadie.
"""
import csv
import io
import json
import zipfile

from django.db import transaction
from django.utils import timezone

from apps.comunidad.models import (
    Denuncia,
    DenunciaRespuesta,
    Publicacion,
    PublicacionGuardada,
    Respuesta,
    Voto,
)
from apps.estadisticas.models import EventoUso
from apps.interacciones import services as interacciones
from apps.interacciones.models import Favorito, Lead, MensajeLead
from apps.vocacional.models import ConsultaIA, TestResultado

from .models import AvatarUsuario

FRASE_CONFIRMACION = "ELIMINAR"


class CuentaNoEliminable(Exception):
    """La baja no procede (confirmación incorrecta, cuenta del equipo...)."""


def _fecha(valor):
    return valor.isoformat() if valor else None


# ---------------------------------------------------------------------
# Derecho de acceso
# ---------------------------------------------------------------------
def datos_personales(usuario):
    """Todos los datos de la persona, agrupados por sección."""
    resultados = (
        TestResultado.objects.filter(usuario=usuario)
        .prefetch_related("respuestas__pregunta")
        .order_by("fecha")
    )
    return {
        "generado_en": _fecha(timezone.now()),
        "perfil": {
            "nombre": usuario.nombre,
            "nombre_visible": usuario.nombre_visible,
            "email": usuario.email,
            "rol": usuario.rol,
            "declara_mayor_18": usuario.declara_mayor_18,
            "acepta_terminos_en": _fecha(usuario.acepta_terminos_en),
            "localidad": str(usuario.localidad) if usuario.localidad else None,
            "rango_etario": usuario.rango_etario,
            "fecha_alta": _fecha(usuario.fecha_alta),
            "ultimo_ingreso": _fecha(usuario.last_login),
            "cuenta_de_google_vinculada": bool(usuario.google_sub),
            "tiene_foto_de_perfil": AvatarUsuario.objects.filter(
                usuario=usuario
            ).exists(),
            "areas_de_interes": [
                a.nombre for a in usuario.areas_interes.order_by("nombre")
            ],
        },
        "test_vocacional": [
            {
                "fecha": _fecha(r.fecha),
                "version_test": r.version_test,
                "estado": r.estado,
                "puntajes": r.puntajes,
                "respuestas_abiertas": r.respuestas_abiertas,
                "devolucion": r.devolucion_ia,
                "respuestas": [
                    {
                        "pregunta": resp.pregunta.texto,
                        "dimension": resp.pregunta.dimension,
                        "valor": resp.valor,
                    }
                    for resp in r.respuestas.all()
                ],
            }
            for r in resultados
        ],
        "favoritos": [
            {
                "carrera": f.carrera.nombre,
                "instituto": f.carrera.instituto.nombre,
                "fecha": _fecha(f.fecha),
            }
            for f in Favorito.objects.filter(usuario=usuario)
            .select_related("carrera__instituto").order_by("fecha")
        ],
        "solicitudes_de_informacion": [
            {
                "carrera": lead.carrera.nombre,
                "instituto": lead.carrera.instituto.nombre,
                "estado": lead.get_estado_display(),
                "consentimiento_otorgado_en": _fecha(lead.consentimiento_en),
                "consentimiento_revocado_en": _fecha(lead.revocado_en),
                "datos_compartidos": "nombre, correo y carrera",
            }
            for lead in Lead.objects.filter(usuario=usuario)
            .select_related("carrera__instituto")
            .order_by("consentimiento_en")
        ],
        "mensajes_de_consultas": [
            {
                "solicitud": m.lead.pk,
                "carrera": m.lead.carrera.nombre,
                "instituto": m.lead.carrera.instituto.nombre,
                "remitente": m.get_remitente_tipo_display(),
                "mensaje": m.cuerpo,
                "enviado_en": _fecha(m.creado_en),
                "leido_en": _fecha(m.leido_en),
            }
            for m in MensajeLead.objects.filter(lead__usuario=usuario)
            .select_related("lead__carrera__instituto")
            .order_by("creado_en", "pk")
        ],
        "actividad": [
            {
                "tipo": e.get_tipo_display(),
                "carrera": e.carrera.nombre if e.carrera else None,
                "instituto": e.instituto.nombre if e.instituto else None,
                "fecha": _fecha(e.fecha),
            }
            for e in EventoUso.objects.filter(usuario=usuario)
            .select_related("carrera", "instituto").order_by("fecha")
        ],
        "devoluciones_con_ia_pedidas": ConsultaIA.objects.filter(
            usuario=usuario
        ).count(),
        "comunidad": {
            "publicaciones": [
                {
                    "tipo": p.get_tipo_display(),
                    "titulo": p.titulo,
                    "texto": p.texto,
                    "instituto": p.instituto.nombre if p.instituto else None,
                    "carrera": p.carrera.nombre if p.carrera else None,
                    "puntaje": p.puntaje,
                    "adjunto": (
                        p.adjunto.nombre if hasattr(p, "adjunto") else None
                    ),
                    "estado": p.get_estado_display(),
                    "fecha": _fecha(p.creada_en),
                }
                for p in Publicacion.objects.filter(autor=usuario)
                .select_related("instituto", "carrera", "adjunto")
                .defer("adjunto__contenido").order_by("creada_en")
            ],
            "respuestas": [
                {
                    "publicacion": r.publicacion.titulo,
                    "texto": r.texto,
                    "estado": r.get_estado_display(),
                    "fecha": _fecha(r.creada_en),
                }
                for r in Respuesta.objects.filter(autor=usuario)
                .select_related("publicacion").order_by("creada_en")
            ],
            "votos": Voto.objects.filter(usuario=usuario).count(),
            "guardadas": [
                {
                    "publicacion": g.publicacion.titulo,
                    "fecha": _fecha(g.guardada_en),
                }
                for g in PublicacionGuardada.objects.filter(usuario=usuario)
                .select_related("publicacion").order_by("guardada_en")
            ],
            "denuncias": [
                {
                    "publicacion": d.publicacion.titulo,
                    "motivo": d.motivo,
                    "fecha": _fecha(d.creada_en),
                }
                for d in Denuncia.objects.filter(usuario=usuario)
                .select_related("publicacion").order_by("creada_en")
            ],
            "denuncias_de_respuestas": [
                {
                    "publicacion": d.respuesta.publicacion.titulo,
                    "motivo": d.motivo,
                    "fecha": _fecha(d.creada_en),
                }
                for d in DenunciaRespuesta.objects.filter(usuario=usuario)
                .select_related("respuesta__publicacion")
                .order_by("creada_en")
            ],
        },
    }


def exportar_json(usuario):
    """Datos personales en JSON (UTF-8, legible)."""
    return json.dumps(
        datos_personales(usuario), ensure_ascii=False, indent=2
    ).encode("utf-8")


def _csv(filas):
    """Lista de diccionarios → CSV con BOM (Excel lo abre con tildes)."""
    salida = io.StringIO()
    if filas:
        columnas = list(filas[0])
        escritor = csv.DictWriter(salida, fieldnames=columnas)
        escritor.writeheader()
        for fila in filas:
            escritor.writerow({
                k: json.dumps(v, ensure_ascii=False)
                if isinstance(v, (dict, list)) else v
                for k, v in fila.items()
            })
    return "﻿" + salida.getvalue()


def exportar_csv(usuario):
    """Datos personales en un ZIP con un CSV por sección."""
    datos = datos_personales(usuario)
    comunidad = datos["comunidad"]
    archivos = {
        "perfil.csv": [datos["perfil"]],
        "test_vocacional.csv": datos["test_vocacional"],
        "favoritos.csv": datos["favoritos"],
        "solicitudes_de_informacion.csv": (
            datos["solicitudes_de_informacion"]
        ),
        "mensajes_de_consultas.csv": datos["mensajes_de_consultas"],
        "actividad.csv": datos["actividad"],
        "comunidad_publicaciones.csv": comunidad["publicaciones"],
        "comunidad_respuestas.csv": comunidad["respuestas"],
        "comunidad_guardadas.csv": comunidad["guardadas"],
        "comunidad_denuncias.csv": comunidad["denuncias"],
        "comunidad_denuncias_respuestas.csv": (
            comunidad["denuncias_de_respuestas"]
        ),
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zip_:
        for nombre, filas in archivos.items():
            zip_.writestr(nombre, _csv(filas))
    return buffer.getvalue()


# ---------------------------------------------------------------------
# Derecho de supresión
# ---------------------------------------------------------------------
def puede_eliminarse(usuario):
    """Las cuentas del equipo y de institutos se dan de baja desde el
    admin, no desde el perfil (evita dejar el panel sin administradoras
    por error)."""
    return not (
        usuario.is_staff
        or usuario.is_superuser
        or usuario.rol != usuario.Rol.ESTUDIANTE
    )


def eliminar_cuenta(usuario, *, confirmacion, contrasena=None):
    """Borra la cuenta y sus datos personales (CU10).

    Exige escribir ``FRASE_CONFIRMACION`` y, si la cuenta tiene contraseña
    local, la contraseña actual. Lanza ``CuentaNoEliminable``.
    """
    if not puede_eliminarse(usuario):
        raise CuentaNoEliminable(
            "Las cuentas del equipo o de institutos se dan de baja desde "
            "el panel de administración."
        )
    if (confirmacion or "").strip().upper() != FRASE_CONFIRMACION:
        raise CuentaNoEliminable(
            f"Para confirmar, escribí {FRASE_CONFIRMACION} en mayúsculas."
        )
    if usuario.has_usable_password() and not usuario.check_password(
        contrasena or ""
    ):
        raise CuentaNoEliminable("La contraseña no es correcta.")

    # Primero se revocan las solicitudes (avisa a los institutos que ya
    # recibieron los datos); después se borra todo junto.
    for lead in Lead.objects.filter(usuario=usuario).exclude(
        estado=Lead.Estado.REVOCADO
    ):
        interacciones.revocar_consentimiento(lead)
    with transaction.atomic():
        # Los eventos de uso quedan sin usuario (SET_NULL); el resto de
        # los datos personales se borra en cascada con la cuenta.
        usuario.delete()
