"""Institutos piloto relevados de sus sitios oficiales (2026-11-17).

Solo se cargan datos que figuran en el sitio de cada instituto. Lo que el
sitio no publica (por ejemplo, turnos de Cruz Roja o requisitos de ORT)
queda vacío para no inventarlo; la ficha lo muestra como sin dato.

Los convenios son pilotos de demostración: el correo de contacto es del
equipo de ESTUGUIA, así los leads de prueba no llegan a un instituto que
todavía no firmó nada. Cuando haya convenio real, se cambia el correo
desde el admin (queda auditado).
"""
from ..models import Convenio, OfertaSede

PRESENCIAL = OfertaSede.Modalidad.PRESENCIAL
A_DISTANCIA = OfertaSede.Modalidad.A_DISTANCIA
DOCUMENTO_CONVENIO = (
    "Convenio piloto de demostración de ESTUGUIA (sin firma; contacto del "
    "equipo)"
)

ORT = {
    "cue": "0201139",
    "instituto": {
        "nombre": "Instituto de Tecnología ORT (Sede Almagro)",
        "sitio_web": "https://www.ort.edu.ar/terciario/carreras.html",
        "email_contacto": "terciarioalmagro@ort.edu.ar",
        "telefono": "011 4958-9000",
    },
    "fuente_contacto": "https://www.ort.edu.ar/terciario/carreras.html",
    "sede_contiene": "Yatay 240",
    "convenio": {
        "tipo": Convenio.Tipo.PILOTO,
        "email_contacto": "ort@estuguia.com.ar",
        "documento": DOCUMENTO_CONVENIO,
    },
    "carreras": [
        {
            "nombre": "Biotecnología",
            "titulo": "Técnico Superior en Química y Biotecnología",
            "duracion_anios": 3,
            "area": "Industria y Técnica",
            "modalidad": PRESENCIAL,
            # «Modalidad de cursada nocturna», lunes a jueves de 19 a 23.
            "turnos": "noche",
            "fuente": "https://www.ort.edu.ar/terciario/carreras.html",
        },
        {
            "nombre": "Sonido y Producción Musical",
            "titulo": "Técnico Superior en Producción Musical",
            "duracion_anios": 2,
            "area": "Diseño y Arte",
            "modalidad": PRESENCIAL,
            "turnos": "noche",
            "fuente": "https://www.ort.edu.ar/terciario/carreras.html",
        },
        {
            # Era el borrador del scraping «Tecnicatura en Ia y Ciencia de
            # Datos»: el sitio la ofrece junto con Analista de Sistemas.
            "reusar_pk": 52,
            "nombre": "IA & Data Science + Analista de Sistemas",
            "titulo": (
                "Analista de Sistemas (2 años) y Tecnicatura en IA y "
                "Ciencia de Datos (+1 semestre)"
            ),
            "duracion_anios": 2,
            "area": "Tecnología e Informática",
            "modalidad": A_DISTANCIA,
            "turnos": "",
            "fuente": "https://www.ort.edu.ar/terciario/carreras.html",
        },
        {
            "nombre": "Diseño Digital 3D + IA",
            "titulo": (
                "Técnico Superior en Diseño Digital (2 años) y Técnico "
                "Superior en Diseño Industrial 3D (+1 año)"
            ),
            "duracion_anios": 2,
            "area": "Diseño y Arte",
            "modalidad": A_DISTANCIA,
            "turnos": "",
            "fuente": "https://www.ort.edu.ar/terciario/carreras.html",
        },
    ],
}

IAG = {
    "cue": "0202335",
    "instituto": {
        "nombre": "Instituto Argentino de Gastronomía (IAG)",
        "sitio_web": "https://www.iag.com.ar",
        "email_contacto": "info@iag.com.ar",
        "telefono": "011 4816-1414",
    },
    "fuente_contacto": "https://www.iag.com.ar/",
    "sede_contiene": "Montevideo 968",
    "convenio": {
        "tipo": Convenio.Tipo.PILOTO,
        "email_contacto": "iag@estuguia.com.ar",
        "documento": DOCUMENTO_CONVENIO,
    },
    # Solo la tecnicatura tiene título oficial; Profesional Gastronómico y
    # Pastelero Profesional dan una certificación propia del IAG.
    "carreras": [
        {
            "reusar_pk": 195,
            "nombre": "Técnico Superior en Gastronomía",
            "titulo": (
                "Técnico Superior en Gastronomía (título oficial, "
                "Resol-2018-102-SSPLINED)"
            ),
            "duracion_anios": 2,
            "area": "Turismo y Gastronomía",
            "modalidad": PRESENCIAL,
            "turnos": "mañana, tarde",
            "requisitos": (
                "Título secundario legalizado, DNI, 2 fotos 4x4, ficha de "
                "aptitud psicofísica, solicitud de inscripción y partida de "
                "nacimiento. Inscripción presencial en Montevideo 968."
            ),
            "fuente": (
                "https://www.iag.com.ar/carreras/"
                "tecnico-superior-en-gastronomia/"
            ),
        },
    ],
    # Duplicados del scraping con el nombre mal recortado.
    "dar_de_baja": [196, 197],
}

REQUISITOS_CRUZ_ROJA = (
    "Estudios secundarios completos. Consultar los requisitos de ingreso "
    "en la sede."
)
CRUZ_ROJA = {
    "cue": "0200539",
    "instituto": {
        "nombre": "Cruz Roja Argentina — Escuela Central",
        "sitio_web": "https://www.cruzroja.org.ar/institutos-superiores",
        "email_contacto": "secretaria.central@cruzroja.org.ar",
        "telefono": "011 4863-7739",
    },
    "fuente_contacto": "https://www.cruzroja.org.ar/institutos-superiores",
    "sede_contiene": "Moreno 3363",
    "convenio": {
        "tipo": Convenio.Tipo.PILOTO,
        "email_contacto": "cruzroja.central@estuguia.com.ar",
        "documento": DOCUMENTO_CONVENIO,
    },
    # El sitio no publica turnos: quedan vacíos.
    "carreras": [
        {
            "nombre": "Enfermería",
            "titulo": "Tecnicatura Superior en Enfermería",
            "duracion_anios": 3,
            "area": "Salud y Bienestar",
            "modalidad": PRESENCIAL,
            "turnos": "",
            "requisitos": REQUISITOS_CRUZ_ROJA,
            "fuente": (
                "https://www.cruzroja.org.ar/institutos-superiores/"
                "enfermeria"
            ),
        },
        {
            "nombre": "Instrumentación Quirúrgica",
            "titulo": "Tecnicatura Superior en Instrumentación Quirúrgica",
            "duracion_anios": 3,
            "area": "Salud y Bienestar",
            "modalidad": PRESENCIAL,
            "turnos": "",
            "requisitos": REQUISITOS_CRUZ_ROJA,
            "fuente": (
                "https://www.cruzroja.org.ar/institutos-superiores/"
                "instrumentacion-quirurgica"
            ),
        },
        {
            "nombre": "Radiología",
            "titulo": "Tecnicatura Superior en Radiología",
            "duracion_anios": 3,
            "area": "Salud y Bienestar",
            "modalidad": PRESENCIAL,
            "turnos": "",
            "requisitos": REQUISITOS_CRUZ_ROJA,
            "fuente": (
                "https://www.cruzroja.org.ar/institutos-superiores/"
                "radiologia"
            ),
        },
        {
            "nombre": "Análisis Clínicos",
            "titulo": "Tecnicatura Superior en Análisis Clínicos",
            "duracion_anios": 3,
            "area": "Salud y Bienestar",
            "modalidad": PRESENCIAL,
            "turnos": "",
            "requisitos": REQUISITOS_CRUZ_ROJA,
            "fuente": (
                "https://www.cruzroja.org.ar/institutos-superiores/"
                "laboratorio-de-analisis-de-clinicos"
            ),
        },
    ],
}

INSTITUTOS_PILOTO = {"ort": ORT, "iag": IAG, "cruz-roja": CRUZ_ROJA}
