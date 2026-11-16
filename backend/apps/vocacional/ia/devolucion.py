"""Formato común de la devolución, venga de la IA o del respaldo."""
import json
from dataclasses import asdict, dataclass, field

IA = "ia"
RESPALDO = "respaldo"


@dataclass
class Devolucion:
    titulo: str
    resumen: str
    fortalezas: list = field(default_factory=list)
    # [{"area_id": int, "nombre": str, "por_que": str}]
    areas: list = field(default_factory=list)
    # [{"carrera_id": int, "motivo": str}] (solo ids que se le pasaron)
    carreras: list = field(default_factory=list)
    proximos_pasos: list = field(default_factory=list)
    fuente: str = RESPALDO
    modelo: str = ""
    # Por qué se usó el respaldo (límite, error de la API, sin clave).
    motivo_respaldo: str = ""

    @property
    def es_ia(self):
        return self.fuente == IA

    def a_json(self):
        return json.dumps(asdict(self), ensure_ascii=False)

    @classmethod
    def desde_json(cls, texto):
        """Lee lo guardado en TestResultado.devolucion_ia."""
        if not texto:
            return None
        try:
            datos = json.loads(texto)
        except (TypeError, ValueError):
            # Devoluciones en texto plano (formato anterior).
            return cls(titulo="Tu devolución", resumen=texto)
        campos = cls.__dataclass_fields__
        return cls(**{k: v for k, v in datos.items() if k in campos})
