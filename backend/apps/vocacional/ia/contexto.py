"""Datos que recibe la devolución (IA o respaldo).

Solo viajan a la IA el perfil RIASEC, lo que la persona escribió (sin
correos ni teléfonos) y carreras reales de la base. Nunca el nombre, el
correo ni otros datos de la cuenta (Ley 25.326).
"""
import re
from dataclasses import dataclass, field

from ..riasec import DIMENSIONES

MAXIMO_TEXTO = 500

TURNOS = [("", "Sin preferencia"), ("mañana", "Mañana"),
          ("tarde", "Tarde"), ("noche", "Noche")]
MODALIDADES = [("", "Sin preferencia"), ("presencial", "Presencial"),
               ("semipresencial", "Semipresencial"),
               ("a_distancia", "A distancia")]

# Preguntas abiertas del paso de contexto (decisión C3).
PREGUNTA_GUSTA = "¿Qué te gusta hacer o qué te entusiasma?"
PREGUNTA_EVITAR = "¿Qué preferís evitar en una carrera o un trabajo?"
PREGUNTA_CURSADA = "¿Cómo te gustaría cursar?"

_CORREO = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_TELEFONO = re.compile(r"(?:\+?\d[\d\s().-]{7,}\d)")


def limpiar_texto(texto):
    """Recorta y quita correos y teléfonos antes de enviarlo a la IA."""
    texto = " ".join((texto or "").split())[:MAXIMO_TEXTO]
    texto = _CORREO.sub("[correo]", texto)
    return _TELEFONO.sub("[teléfono]", texto)


@dataclass
class Preferencias:
    gusta: str = ""
    evitar: str = ""
    zona: str = ""
    turno: str = ""
    modalidad: str = ""

    @classmethod
    def desde(cls, datos):
        turnos = dict(TURNOS)
        modalidades = dict(MODALIDADES)
        return cls(
            gusta=limpiar_texto(datos.get("gusta")),
            evitar=limpiar_texto(datos.get("evitar")),
            zona=limpiar_texto(datos.get("zona"))[:80],
            turno=datos.get("turno") if datos.get("turno") in turnos else "",
            modalidad=(datos.get("modalidad")
                       if datos.get("modalidad") in modalidades else ""),
        )

    @property
    def turno_texto(self):
        return dict(TURNOS).get(self.turno, "") if self.turno else ""

    @property
    def modalidad_texto(self):
        return (dict(MODALIDADES).get(self.modalidad, "")
                if self.modalidad else "")

    def cursada_texto(self):
        partes = []
        if self.zona:
            partes.append(f"zona: {self.zona}")
        if self.turno:
            partes.append(f"turno: {self.turno_texto.lower()}")
        if self.modalidad:
            partes.append(f"modalidad: {self.modalidad_texto.lower()}")
        return ", ".join(partes)

    def como_respuestas_abiertas(self):
        """Formato de TestResultado.respuestas_abiertas (decisión C3)."""
        filas = [
            (PREGUNTA_GUSTA, self.gusta),
            (PREGUNTA_EVITAR, self.evitar),
            (PREGUNTA_CURSADA, self.cursada_texto()),
        ]
        return [{"pregunta": p, "respuesta": r} for p, r in filas if r]


@dataclass
class Contexto:
    perfil: object  # riasec.Perfil
    afines: list  # [riasec.AreaAfin], ordenadas por afinidad
    preferencias: Preferencias = field(default_factory=Preferencias)
    # [(carrera, area_afin)]: lista cerrada y ordenada que elige el backend
    # (riasec.elegir_carreras). La IA solo la explica, no la cambia.
    elegidas: list = field(default_factory=list)

    @classmethod
    def armar(cls, perfil, preferencias):
        """Arma el contexto completo de forma determinista."""
        from .. import riasec

        afines = riasec.recomendar(
            perfil, turno=preferencias.turno, modalidad=preferencias.modalidad
        )
        return cls(perfil=perfil, afines=afines, preferencias=preferencias,
                   elegidas=riasec.elegir_carreras(afines))

    def carreras(self):
        return [carrera for carrera, _ in self.elegidas]

    def ids_carreras(self):
        return [c.pk for c in self.carreras()]

    def _carrera_para_ia(self, orden, carrera, afin):
        from .. import riasec

        return {
            "orden": orden,
            "carrera_id": carrera.pk,
            "nombre": carrera.nombre,
            "instituto": carrera.instituto.nombre,
            "area": afin.area.nombre,
            "titulo": carrera.titulo or None,
            "duracion_anios": (
                float(carrera.duracion_anios)
                if carrera.duracion_anios is not None else None
            ),
            "publicada_en_estuguia": carrera.publicada,
            "coincide_turno": riasec.coincide_turno(
                carrera, self.preferencias.turno
            ),
            "coincide_modalidad": riasec.coincide_modalidad(
                carrera, self.preferencias.modalidad
            ),
        }

    def para_ia(self):
        """Diccionario serializable que se envía al modelo."""
        return {
            "perfil_riasec": {
                "codigo": self.perfil.codigo,
                "puntajes_0_a_100": {
                    f"{d} ({DIMENSIONES[d]['nombre']})":
                    self.perfil.puntajes[d]
                    for d in self.perfil.ranking
                },
            },
            "lo_que_escribio": {
                "le_gusta": self.preferencias.gusta or "(no respondió)",
                "prefiere_evitar": (
                    self.preferencias.evitar or "(no respondió)"
                ),
                "preferencias_de_cursada":
                    self.preferencias.cursada_texto() or "(sin preferencias)",
            },
            "areas_afines_en_orden": [
                {
                    "orden": i,
                    "area_id": afin.area.pk,
                    "nombre": afin.area.nombre,
                    "codigo_riasec": afin.area.codigo_riasec,
                    "afinidad_0_a_100": afin.afinidad,
                }
                for i, afin in enumerate(self.afines, start=1)
            ],
            "carreras_elegidas_en_orden": [
                self._carrera_para_ia(i, carrera, afin)
                for i, (carrera, afin) in enumerate(self.elegidas, start=1)
            ],
        }
