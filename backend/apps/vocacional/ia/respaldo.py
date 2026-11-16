"""Devolución de respaldo (sin IA): se arma con reglas fijas.

Se usa cuando no hay clave de API, se alcanzó el límite diario o Gemini
falla o tarda demasiado. El test funciona igual y recomienda exactamente
las mismas áreas y carreras, en el mismo orden, que la versión con IA.
"""
from ..riasec import DIMENSIONES, coincide_modalidad, coincide_turno
from .devolucion import RESPALDO, Devolucion


def motivo_area(afin):
    letras = [x for x in afin.area.codigo_riasec if x in DIMENSIONES]
    nombres = " y ".join(DIMENSIONES[x]["nombre"].lower() for x in letras)
    return (
        f"Combina lo {nombres}, que coincide con tu perfil "
        f"({afin.afinidad}% de afinidad)."
    )


def motivo_carrera(carrera, afin, preferencias=None):
    partes = [f"Es del área {afin.area.nombre} y se dicta en "
              f"{carrera.instituto.nombre}."]
    if preferencias is not None:
        coincidencias = []
        if coincide_turno(carrera, preferencias.turno):
            coincidencias.append(f"turno {preferencias.turno}")
        if coincide_modalidad(carrera, preferencias.modalidad):
            coincidencias.append(
                f"modalidad {preferencias.modalidad_texto.lower()}"
            )
        if coincidencias:
            partes.append(
                "Coincide con tu preferencia de " + " y ".join(coincidencias)
                + "."
            )
    return " ".join(partes)


def devolucion_respaldo(contexto, motivo=""):
    perfil = contexto.perfil
    preferencias = contexto.preferencias
    principal, segunda = perfil.ranking[0], perfil.ranking[1]
    d1, d2 = DIMENSIONES[principal], DIMENSIONES[segunda]

    resumen = (
        f"Tu perfil es {perfil.codigo}: te destacás en lo "
        f"{d1['nombre'].lower()} ({d1['le_gusta']}) y en lo "
        f"{d2['nombre'].lower()} ({d2['le_gusta']})."
    )
    if preferencias.gusta:
        resumen += (
            " Lo que contaste sobre lo que te gusta es una buena pista para "
            "elegir entre las opciones de abajo."
        )

    fortalezas = []
    for letra in perfil.principales:
        for fortaleza in DIMENSIONES[letra]["fortalezas"]:
            if fortaleza not in fortalezas:
                fortalezas.append(fortaleza)
    fortalezas = [f[0].upper() + f[1:] for f in fortalezas[:4]]

    pasos = [
        "Abrí las áreas recomendadas en el buscador y compará duración, "
        "sedes y requisitos.",
    ]
    if preferencias.turno or preferencias.modalidad or preferencias.zona:
        pasos.append(
            "Usá los filtros de turno, modalidad y zona del buscador para "
            "ver solo lo que se adapta a cómo querés cursar."
        )
    pasos += [
        "Consultá las fechas de inscripción y los requisitos directamente "
        "con cada instituto.",
        "Si podés, conversá tu resultado con un/a orientador/a vocacional.",
    ]

    return Devolucion(
        titulo=f"Tu perfil {perfil.codigo}: {d1['nombre']} y {d2['nombre']}",
        resumen=resumen,
        fortalezas=fortalezas,
        areas=[
            {"area_id": afin.area.pk, "nombre": afin.area.nombre,
             "por_que": motivo_area(afin)}
            for afin in contexto.afines
        ],
        carreras=[
            {"carrera_id": carrera.pk, "area_id": afin.area.pk,
             "motivo": motivo_carrera(carrera, afin, preferencias)}
            for carrera, afin in contexto.elegidas
        ],
        proximos_pasos=pasos,
        fuente=RESPALDO,
        motivo_respaldo=motivo,
    )
