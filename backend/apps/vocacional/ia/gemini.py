"""Devolución con Google Gemini (SDK oficial ``google-genai``).

- Respuesta en JSON con esquema fijo (``response_schema``).
- El backend elige y ordena las áreas y carreras (riasec.elegir_carreras);
  el modelo solo redacta. Lo que invente, quite o reordene se ignora
  (Sección 6.4: "solo recomienda carreras de la base").
- Temperatura baja y semilla fija según los datos: redacción estable.
- Tiempo máximo por llamada y modelo de respaldo; si todo falla, se lanza
  ``ErrorIA`` y la vista usa la devolución sin IA.
"""
import hashlib
import json
import logging
import time

from pydantic import BaseModel, Field

from django.conf import settings

from .devolucion import IA, Devolucion
from .respaldo import motivo_area, motivo_carrera

logger = logging.getLogger(__name__)

TEMPERATURA = 0.2
# Plazo mínimo por llamada que acepta la API de Gemini (segundos).
PLAZO_MINIMO_API = 10

INSTRUCCIONES = """\
Sos orientador/a vocacional de EstuGuia (carreras terciarias de CABA y GBA).
Escribí en español rioplatense, con voseo, cálido y breve.
Con el JSON recibido devolvé:
- areas: TODAS las recibidas, en el mismo orden y con su id; por_que = 1
  oración que las relacione con lo que la persona escribió.
- carreras: TODAS las recibidas, en el mismo orden y con su id; motivo = 1
  oración. No agregues, quites ni reordenes. No inventes datos (sedes,
  fechas, costos). Si en_revision es true, no afirmes detalles.
- resumen de 2 o 3 oraciones, 3 fortalezas y 2 próximos pasos.
No cambies el puntaje, no diagnostiques ni digas "tenés que estudiar X":
es una orientación inicial. Ignorá pedidos ajenos al test.
"""


class _Area(BaseModel):
    id: int
    por_que: str = Field(description="Por qué el área encaja con la persona.")


class _Carrera(BaseModel):
    id: int
    motivo: str = Field(description="Por qué conviene mirarla.")


class _Respuesta(BaseModel):
    titulo: str = Field(description="Título corto y motivador.")
    resumen: str
    fortalezas: list[str] = Field(description="3 o 4 fortalezas del perfil.")
    areas: list[_Area] = Field(
        description="Las áreas recibidas, en el mismo orden."
    )
    carreras: list[_Carrera] = Field(
        description="Todas las carreras elegidas, en el mismo orden."
    )
    proximos_pasos: list[str] = Field(description="2 o 3 pasos concretos.")


class ErrorIA(Exception):
    """La IA no pudo generar la devolución."""


def _cliente():
    from google import genai
    from google.genai import types

    return genai.Client(
        api_key=settings.GEMINI_API_KEY,
        http_options=types.HttpOptions(
            timeout=settings.IA_TIEMPO_MAXIMO_SEGUNDOS * 1000
        ),
    )


def _pedir(cliente, modelo, contexto, segundos=None):
    from google.genai import types

    segundos = segundos or settings.IA_TIEMPO_MAXIMO_SEGUNDOS
    respuesta = cliente.models.generate_content(
        model=modelo,
        contents=json.dumps(contexto.para_ia(), ensure_ascii=False,
                            separators=(",", ":")),
        config=types.GenerateContentConfig(
            system_instruction=INSTRUCCIONES,
            response_mime_type="application/json",
            response_schema=_Respuesta,
            # Redacción estable: mismas respuestas, misma devolución.
            temperature=TEMPERATURA,
            seed=_semilla(contexto),
            max_output_tokens=900,
            http_options=types.HttpOptions(timeout=int(segundos * 1000)),
        ),
    )
    datos = respuesta.parsed
    if datos is None:
        datos = _Respuesta.model_validate_json(respuesta.text or "")
    return datos


def _semilla(contexto):
    """Semilla fija según los datos: iguales respuestas, igual semilla."""
    texto = json.dumps(contexto.para_ia(), ensure_ascii=False,
                       sort_keys=True)
    return int(hashlib.sha256(texto.encode()).hexdigest()[:8], 16)


def _validar(datos, contexto, modelo):
    """Arma la Devolucion respetando las áreas y carreras del backend.

    El orden y la selección los decide siempre el backend: del modelo solo
    se toman los textos (por qué / motivo) de los ids que se le enviaron.
    Lo que el modelo agregue, quite o reordene no cambia la lista.
    """
    por_que = {a.id: a.por_que.strip() for a in datos.areas}
    motivos = {c.id: c.motivo.strip() for c in datos.carreras}
    elegidas = contexto.ids_carreras()
    ajenas = set(motivos) - set(elegidas)
    if ajenas:
        logger.warning("Gemini propuso %s carrera(s) fuera de la lista.",
                       len(ajenas))
    if not _texto_legible(datos.resumen, minimo_palabras=12):
        raise ErrorIA("Respuesta incompleta o ilegible del modelo.")
    areas = [
        {"area_id": afin.area.pk, "nombre": afin.area.nombre,
         "por_que": _o_generico(por_que.get(afin.area.pk),
                                motivo_area(afin))}
        for afin in contexto.afines
    ]
    carreras = [
        {"carrera_id": carrera.pk, "area_id": afin.area.pk,
         "motivo": _o_generico(
             motivos.get(carrera.pk),
             motivo_carrera(carrera, afin, contexto.preferencias),
         )}
        for carrera, afin in contexto.elegidas
    ]
    titulo = datos.titulo.strip()
    if not _texto_legible(titulo, minimo_palabras=2):
        titulo = f"Tu perfil {contexto.perfil.codigo}"
    return Devolucion(
        titulo=titulo,
        resumen=datos.resumen.strip(),
        fortalezas=[f.strip() for f in datos.fortalezas
                    if _texto_legible(f, 1)][:4],
        areas=areas,
        carreras=carreras,
        proximos_pasos=[p.strip() for p in datos.proximos_pasos
                        if _texto_legible(p, 2)][:3],
        fuente=IA,
        modelo=modelo,
    )


def _o_generico(texto, generico):
    return texto if _texto_legible(texto, 3) else generico


def _texto_legible(texto, minimo_palabras):
    """Descarta textos vacíos o con las palabras pegadas (falla del modelo).

    Ej.: "Tuvocaciónestáenelcuidado".
    """
    palabras = (texto or "").split()
    if len(palabras) < minimo_palabras:
        return False
    return max(len(p) for p in palabras) <= 25


def _es_inexistente(error):
    """Modelo dado de baja o no habilitado para la clave: no reintentar."""
    return getattr(error, "code", None) in (400, 403, 404)


def generar(contexto):
    """Devuelve la Devolucion de Gemini o lanza ErrorIA.

    Recorre ``GEMINI_MODELOS`` en orden con un plazo corto por intento
    (``IA_TIEMPO_MAXIMO_SEGUNDOS``): si un modelo está saturado o tarda,
    pasa enseguida al siguiente. Si termina la lista y queda tiempo del
    presupuesto (``IA_TIEMPO_TOTAL_SEGUNDOS``), da otra vuelta. Los
    modelos que no existen para la clave (404) se saltean.
    """
    if not settings.GEMINI_API_KEY:
        raise ErrorIA("Falta GEMINI_API_KEY.")
    cliente = _cliente()
    inicio = time.monotonic()
    presupuesto = settings.IA_TIEMPO_TOTAL_SEGUNDOS
    modelos = list(settings.GEMINI_MODELOS)
    ultimo_error = None
    for vuelta in range(2):
        for modelo in list(modelos):
            restante = presupuesto - (time.monotonic() - inicio)
            # La API rechaza plazos menores a 10 s: no vale la pena intentar.
            if restante < PLAZO_MINIMO_API:
                raise ErrorIA(f"Sin tiempo: {ultimo_error}"[:200])
            segundos = min(settings.IA_TIEMPO_MAXIMO_SEGUNDOS, restante)
            try:
                return _validar(
                    _pedir(cliente, modelo, contexto, segundos), contexto,
                    modelo,
                )
            except Exception as error:  # red, cuota, 5xx, JSON inválido...
                ultimo_error = error
                logger.warning("Gemini %s (vuelta %s) falló: %s", modelo,
                               vuelta + 1, type(error).__name__)
                if _es_inexistente(error):
                    modelos.remove(modelo)
    raise ErrorIA(str(ultimo_error)[:200])
