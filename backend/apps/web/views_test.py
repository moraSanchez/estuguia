"""Test vocacional RIASEC con devolución por IA (RF07, RF08, RF21).

Flujo: presentación → 24 preguntas (1 a 5) → preguntas abiertas de
contexto → resultado. El puntaje lo calcula el servidor con reglas fijas
(apps.vocacional.riasec); la IA solo redacta la devolución y nunca cambia
el puntaje. Post/Redirect/Get: recargar el resultado no vuelve a consultar
la IA.

- Con sesión iniciada, el resultado queda en el historial del perfil.
- Sin sesión, el último resultado se guarda en la sesión del navegador.
"""
import math
from urllib.parse import quote

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.http import urlencode
from django.views.decorators.http import require_POST

from apps.catalogo.models import AreaEstudio, Carrera
from apps.vocacional import ia, riasec
from apps.vocacional import selectors as vocacional_selectors
from apps.vocacional import services as vocacional_services
from apps.vocacional.ia.contexto import (
    MODALIDADES,
    PREGUNTA_CURSADA,
    PREGUNTA_EVITAR,
    PREGUNTA_GUSTA,
    TURNOS,
)

SESION_ULTIMO_TEST = "ultimo_test"

# Escala de respuesta de cada pregunta.
OPCIONES_ESCALA = [(1, "Nada"), (2, "Poco"), (3, "Algo"), (4, "Bastante"),
                   (5, "Mucho")]


def _clave_sesion(request):
    if not request.session.session_key:
        request.session.save()
    return request.session.session_key


def test_vocacional(request):
    version, preguntas = vocacional_selectors.preguntas_test()
    if request.method == "POST":
        return _procesar(request)
    return render(
        request,
        "web/test_vocacional.html",
        {
            "version_test": version or "",
            "datos_test": {"total": len(preguntas)},
            "bloques": _bloques(preguntas),
            "total_preguntas": len(preguntas),
            "turnos": TURNOS,
            "modalidades": MODALIDADES,
            "ia_restantes": vocacional_services.consultas_ia_restantes(
                request.user, request.session.session_key or ""
            ),
            "limite_ia": settings.IA_LIMITE_TESTS_DIARIOS,
            "whatsapp_orientacion": orientacion_whatsapp(),
            "opciones_escala": OPCIONES_ESCALA,
        },
    )


PREGUNTAS_POR_BLOQUE = 4


def _bloques(preguntas):
    """Preguntas agrupadas en bloques de 4: [[(índice, texto), ...], ...]."""
    numeradas = [(i, p["texto"]) for i, p in enumerate(preguntas)]
    return [
        numeradas[i:i + PREGUNTAS_POR_BLOQUE]
        for i in range(0, len(numeradas), PREGUNTAS_POR_BLOQUE)
    ]


def _leer_respuestas(request, preguntas):
    valores = []
    for i in range(len(preguntas)):
        valor = request.POST.get(f"r{i}", "")
        if not valor.isdigit() or not 1 <= int(valor) <= 5:
            return None
        valores.append(int(valor))
    return valores


def _procesar(request):
    version, preguntas = vocacional_selectors.cuestionario()
    if request.POST.get("version", "") != str(version or ""):
        messages.warning(
            request,
            "El cuestionario se actualizó mientras lo respondías. Volvé a "
            "empezar, por favor.",
        )
        return redirect("web:test_vocacional")
    valores = _leer_respuestas(request, preguntas)
    if valores is None:
        messages.error(request, "Faltan respuestas: completá todo el test.")
        return redirect("web:test_vocacional")

    perfil = riasec.calcular_perfil([p["dim"] for p in preguntas], valores)
    preferencias = ia.Preferencias.desde(request.POST)
    contexto = ia.Contexto.armar(perfil, preferencias)

    sesion = _clave_sesion(request)
    usar_ia = vocacional_services.puede_usar_ia(request.user, sesion)
    devolucion = ia.generar_devolucion(
        contexto, usar_ia=usar_ia, motivo_sin_ia=ia.MOTIVO_LIMITE
    )
    if usar_ia and devolucion.motivo_respaldo != ia.MOTIVO_SIN_IA:
        vocacional_services.registrar_consulta_ia(
            request.user, sesion, devolucion
        )

    if request.user.is_authenticated:
        resultado = vocacional_services.guardar_resultado(
            request.user, version=version,
            preguntas=[p["obj"] for p in preguntas], valores=valores,
            perfil=perfil, preferencias=preferencias, devolucion=devolucion,
        )
        return redirect("web:test_resultado_guardado", pk=resultado.pk)

    request.session[SESION_ULTIMO_TEST] = {
        "fecha": timezone.now().isoformat(),
        "puntajes": perfil.puntajes,
        "preferencias": preferencias.__dict__,
        "devolucion": devolucion.a_json(),
    }
    return redirect("web:test_resultado")


# ---------------------------------------------------------------------
# Resultado
# ---------------------------------------------------------------------
def _url_buscar(area_id, preferencias):
    parametros = [("area", area_id)]
    if preferencias.get("turno"):
        parametros.append(("turno", preferencias["turno"]))
    if preferencias.get("modalidad"):
        parametros.append(("modalidad", preferencias["modalidad"]))
    return f"{reverse('web:buscar')}?{urlencode(parametros)}"


# Color de cada dimensión en el resultado (clases de Tailwind).
COLORES = {
    "R": {"barra": "bg-amber-500", "suave": "bg-amber-50 text-amber-700"},
    "I": {"barra": "bg-brand-600", "suave": "bg-brand-50 text-brand-700"},
    "A": {"barra": "bg-rose-500", "suave": "bg-rose-50 text-rose-600"},
    "S": {"barra": "bg-emerald-500",
          "suave": "bg-emerald-50 text-emerald-700"},
    "E": {"barra": "bg-indigoSoft-600",
          "suave": "bg-indigoSoft-50 text-indigoSoft-600"},
    "C": {"barra": "bg-slate-500", "suave": "bg-slate-100 text-slate-700"},
}


def orientacion_whatsapp():
    """Enlace wa.me con el mensaje precargado (número desde el .env)."""
    numero = "".join(c for c in settings.ORIENTACION_WHATSAPP if c.isdigit())
    return f"https://wa.me/{numero}?text={quote(settings.ORIENTACION_MENSAJE)}"


def _radar(perfil, centro=120, radio=86):
    """Puntos del gráfico radar (SVG) de las 6 dimensiones."""

    def punto(indice, proporcion):
        angulo = math.radians(-90 + indice * 60)
        return (round(centro + radio * proporcion * math.cos(angulo), 1),
                round(centro + radio * proporcion * math.sin(angulo), 1))

    def poligono(proporciones):
        return " ".join(
            f"{x:.1f},{y:.1f}" for x, y in (
                punto(i, p) for i, p in enumerate(proporciones)
            )
        )

    # Las coordenadas van como texto con punto decimal: si se pasan como
    # números, Django las localiza ("45,5") y el SVG las lee como 0.
    ejes = []
    for i, letra in enumerate(riasec.ORDEN):
        x, y = punto(i, 1)
        lx, ly = punto(i, 1.2)
        ejes.append({"letra": letra, "x": f"{x:.1f}", "y": f"{y:.1f}",
                     "lx": f"{lx:.1f}", "ly": f"{ly:.1f}",
                     "destacada": letra in perfil.codigo})
    return {
        "perfil": poligono([perfil.puntajes[d] / 100 for d in riasec.ORDEN]),
        "grilla": [poligono([n] * 6) for n in (0.25, 0.5, 0.75, 1)],
        "ejes": ejes,
        "centro": str(centro),
    }


def _cursada(carrera):
    """Modalidades y turnos de la carrera (de sus ofertas por sede)."""
    modalidades, turnos = [], []
    for oferta in carrera.ofertas.all():
        modalidad = oferta.get_modalidad_display()
        if modalidad not in modalidades:
            modalidades.append(modalidad)
        for turno in (oferta.turnos or "").split(","):
            turno = turno.strip().capitalize()
            if turno and turno not in turnos:
                turnos.append(turno)
    return modalidades, turnos


def _contexto_resultado(puntajes, devolucion_json, preferencias, fecha):
    perfil = riasec.perfil_desde_puntajes(puntajes)
    devolucion = ia.Devolucion.desde_json(devolucion_json)
    areas_db = AreaEstudio.objects.in_bulk(
        [a["area_id"] for a in devolucion.areas]
    )
    afinidad = {
        afin.area.pk: afin.afinidad for afin in riasec.areas_afines(perfil, 8)
    }
    areas = [
        {**a, "codigo": areas_db[a["area_id"]].codigo_riasec,
         "afinidad": afinidad.get(a["area_id"], 0),
         "url": _url_buscar(a["area_id"], preferencias)}
        for a in devolucion.areas if a["area_id"] in areas_db
    ]
    nombres_area = {a["area_id"]: a["nombre"] for a in areas}
    carreras_db = (
        Carrera.objects.select_related("instituto")
        .prefetch_related("ofertas")
        .in_bulk([c["carrera_id"] for c in devolucion.carreras])
    )
    carreras = []
    for item in devolucion.carreras:
        carrera = carreras_db.get(item["carrera_id"])
        if carrera is None or carrera.estado == Carrera.Estado.DADA_DE_BAJA:
            continue
        area_id = item.get("area_id") or carrera.area_id
        modalidades, turnos = _cursada(carrera)
        carreras.append({
            "carrera": carrera,
            "motivo": item["motivo"],
            "publicada": carrera.estado == Carrera.Estado.PUBLICADA,
            "area": nombres_area.get(area_id, ""),
            "modalidades": modalidades,
            "turnos": turnos,
            "url_similares": (
                _url_buscar(area_id, preferencias) if area_id
                else reverse("web:buscar")
            ),
        })
    dimensiones = [
        {**d, **COLORES[d["letra"]], "destacada": d["letra"] in perfil.codigo}
        for d in perfil.descripcion()
    ]
    return {
        "perfil": perfil,
        "dimensiones": dimensiones,
        "codigo_detalle": [d for d in dimensiones if d["destacada"]],
        "radar": _radar(perfil),
        "devolucion": devolucion,
        "areas": areas,
        "carreras": carreras,
        "preferencias": preferencias,
        "url_principal": areas[0]["url"] if areas else reverse("web:buscar"),
        "fecha": fecha,
        "whatsapp_orientacion": orientacion_whatsapp(),
    }


def _datos_regenerar(request, devolucion):
    """Si el resultado no tiene análisis con IA, cuántos intentos quedan."""
    if devolucion.es_ia:
        return {"puede_regenerar": False}
    return {
        "puede_regenerar": True,
        "ia_restantes": vocacional_services.consultas_ia_restantes(
            request.user, request.session.session_key or ""
        ),
    }


def test_resultado(request):
    """Último resultado de la sesión (personas sin cuenta)."""
    datos = request.session.get(SESION_ULTIMO_TEST)
    if not datos:
        return redirect("web:test_vocacional")
    contexto = _contexto_resultado(
        datos["puntajes"], datos["devolucion"], datos["preferencias"],
        parse_datetime(datos["fecha"]),
    )
    return render(request, "web/test_resultado.html", {
        **contexto, **_datos_regenerar(request, contexto["devolucion"]),
        "guardado": False,
        "url_regenerar": reverse("web:test_resultado_regenerar_sesion"),
    })


@login_required(login_url="web:ingresar")
def test_resultado_guardado(request, pk):
    resultado = vocacional_selectors.resultado_de(request.user, pk)
    if resultado is None:
        raise Http404("Resultado no encontrado.")
    puntajes = resultado.puntajes.get("porcentajes") or resultado.puntajes
    preferencias = _preferencias_guardadas(resultado)
    contexto = _contexto_resultado(
        puntajes, resultado.devolucion_ia, preferencias, resultado.fecha
    )
    return render(request, "web/test_resultado.html", {
        **contexto, **_datos_regenerar(request, contexto["devolucion"]),
        "guardado": True, "resultado": resultado,
        "url_regenerar": reverse("web:test_resultado_regenerar",
                                 args=[resultado.pk]),
    })


def _preferencias_guardadas(resultado):
    """Preferencias del test (gustos, qué evitar y cursada) guardadas en
    las respuestas abiertas del resultado."""
    preferencias = {}
    inversa = {e.lower(): v for v, e in MODALIDADES}
    for fila in resultado.respuestas_abiertas or []:
        pregunta = fila.get("pregunta")
        respuesta = fila.get("respuesta", "")
        if pregunta == PREGUNTA_GUSTA:
            preferencias["gusta"] = respuesta
        elif pregunta == PREGUNTA_EVITAR:
            preferencias["evitar"] = respuesta
        elif pregunta == PREGUNTA_CURSADA:
            for parte in respuesta.split(", "):
                clave, _, valor = parte.partition(": ")
                if clave == "zona":
                    preferencias["zona"] = valor
                elif clave == "turno":
                    preferencias["turno"] = valor
                elif clave == "modalidad":
                    preferencias["modalidad"] = inversa.get(valor, "")
    return preferencias


@login_required(login_url="web:ingresar")
@require_POST
def test_resultado_borrar(request, pk):
    resultado = vocacional_selectors.resultado_de(request.user, pk)
    if resultado is not None:
        vocacional_services.borrar_resultado(resultado)
        messages.success(
            request, "Borramos ese resultado, con tus respuestas y la "
            "devolución."
        )
    return redirect(f"{reverse('web:perfil')}#historial-test")


# ---------------------------------------------------------------------
# Regenerar el análisis con IA de un resultado ya calculado
# ---------------------------------------------------------------------
def _contexto_guardado(puntajes, devolucion, preferencias):
    """Rearma el contexto con las MISMAS áreas y carreras del resultado.

    No se recalcula la selección: la IA vuelve a redactar exactamente lo
    que ya se le había mostrado a la persona, en el mismo orden.
    """
    perfil = riasec.perfil_desde_puntajes(puntajes)
    afinidad = {
        a.area.pk: a.afinidad for a in riasec.areas_afines(perfil, 8)
    }
    areas = AreaEstudio.objects.in_bulk(
        [a["area_id"] for a in devolucion.areas]
    )
    afines = [
        riasec.AreaAfin(area=areas[a["area_id"]],
                        afinidad=afinidad.get(a["area_id"], 0))
        for a in devolucion.areas if a["area_id"] in areas
    ]
    por_area = {afin.area.pk: afin for afin in afines}
    carreras = (
        Carrera.objects.select_related("instituto")
        .prefetch_related("ofertas")
        .in_bulk([c["carrera_id"] for c in devolucion.carreras])
    )
    elegidas = []
    for item in devolucion.carreras:
        carrera = carreras.get(item["carrera_id"])
        afin = por_area.get(item.get("area_id"))
        if afin is None and afines:
            afin = afines[0]
        if carrera is None or afin is None:
            continue
        carrera.publicada = carrera.estado == Carrera.Estado.PUBLICADA
        afin.carreras.append(carrera)
        elegidas.append((carrera, afin))
    return ia.Contexto(
        perfil=perfil, afines=afines,
        preferencias=ia.Preferencias.desde(preferencias),
        elegidas=elegidas,
    )


def _regenerar(request, puntajes, devolucion_json, preferencias):
    """Devuelve el JSON de la nueva devolución con IA, o None."""
    devolucion = ia.Devolucion.desde_json(devolucion_json)
    if devolucion.es_ia:
        return None
    sesion = _clave_sesion(request)
    if not vocacional_services.puede_usar_ia(request.user, sesion):
        messages.info(
            request,
            "Por hoy ya usaste tus análisis con IA. Mañana vas a poder "
            "regenerarlo.",
        )
        return None
    contexto = _contexto_guardado(puntajes, devolucion, preferencias)
    nueva = ia.generar_devolucion(contexto)
    if nueva.motivo_respaldo != ia.MOTIVO_SIN_IA:
        vocacional_services.registrar_consulta_ia(request.user, sesion,
                                                  nueva)
    if not nueva.es_ia:
        messages.info(
            request,
            "La IA no está respondiendo en este momento. Probá de nuevo en "
            "unos minutos.",
        )
        return None
    messages.success(request, "Listo: actualizamos tu análisis con IA.")
    return nueva.a_json()


@login_required(login_url="web:ingresar")
@require_POST
def test_resultado_regenerar(request, pk):
    resultado = vocacional_selectors.resultado_de(request.user, pk)
    if resultado is None:
        raise Http404("Resultado no encontrado.")
    puntajes = resultado.puntajes.get("porcentajes") or resultado.puntajes
    nueva = _regenerar(request, puntajes, resultado.devolucion_ia,
                       _preferencias_guardadas(resultado))
    if nueva:
        vocacional_services.actualizar_devolucion(resultado, nueva)
    return redirect("web:test_resultado_guardado", pk=pk)


@require_POST
def test_resultado_regenerar_sesion(request):
    datos = request.session.get(SESION_ULTIMO_TEST)
    if not datos:
        return redirect("web:test_vocacional")
    nueva = _regenerar(request, datos["puntajes"], datos["devolucion"],
                       datos["preferencias"])
    if nueva:
        datos["devolucion"] = nueva
        request.session[SESION_ULTIMO_TEST] = datos
    return redirect("web:test_resultado")
