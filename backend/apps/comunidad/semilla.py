"""Contenido inicial de la comunidad para presentar ESTUGUIA.

Carga personas ficticias, sus consultas con respuestas y votos, y dos
conversaciones con la Escuela Da Vinci. Lo usa el comando
``seed_comunidad_demo``.

- Todo cuelga de cuentas con correo ``@DOMINIO``: así se reconoce y se
  borra lo cargado sin tocar nada más. El dominio ``.example`` está
  reservado (RFC 2606): no puede ser de una persona real ni recibir correo.
- Se escribe directo en la base, sin los servicios que mandan correos o
  registran eventos de uso. Tampoco se crean favoritos ni reseñas, para no
  alterar la popularidad ni puntuar institutos reales.
- Las respuestas del instituto usan solo datos del catálogo.
"""
from datetime import datetime, time, timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.catalogo.models import Carrera
from apps.cuentas.models import Usuario
from apps.estadisticas.cuentas_institucionales import (
    ErrorCuenta,
    buscar_instituto,
)
from apps.estadisticas.models import EventoUso
from apps.interacciones.models import Lead, MensajeLead
from apps.interacciones.services import acepta_leads

from .models import Publicacion, Relacion, Respuesta, Voto

DOMINIO = "miestuguia.example"
INSTITUTO = "Escuela Da Vinci"
# Protagonista de la conversación abierta: la única que puede iniciar
# sesión, y solo si se le pasa una contraseña al comando.
PROTAGONISTA = "lucia.ferreyra"

ASPIRANTE = Relacion.ASPIRANTE
ESTUDIANTE = Relacion.ESTUDIANTE
EGRESADO = Relacion.EGRESADO
Categoria = Publicacion.Categoria

# usuario: (nombre, relación, días desde que se registró)
PERSONAS = {
    "lucia.ferreyra": ("Lucía Ferreyra", ASPIRANTE, 48),
    "tomas.quiroga": ("Tomás Quiroga", ESTUDIANTE, 61),
    "camila.sosa": ("Camila Sosa", ASPIRANTE, 40),
    "nicolas.bravo": ("Nicolás Bravo", EGRESADO, 72),
    "julieta.paz": ("Julieta Paz", ESTUDIANTE, 55),
    "matias.ledesma": ("Matías Ledesma", ASPIRANTE, 33),
    "rocio.villalba": ("Rocío Villalba", EGRESADO, 66),
    "facundo.acosta": ("Facundo Acosta", ESTUDIANTE, 44),
}

# Cada momento es (días atrás, hora). Las respuestas van en orden.
PUBLICACIONES = [
    {
        "autor": "matias.ledesma",
        "categoria": Categoria.CURSADA,
        "titulo": "¿Se puede trabajar y estudiar a la vez?",
        "texto": (
            "Trabajo de 9 a 17 en un local y quiero arrancar una "
            "tecnicatura a la noche. ¿Cómo se organizan con los parciales "
            "y los trabajos prácticos? Me da miedo no llegar."
        ),
        "momento": (19, "20:14"),
        "votos": ["tomas.quiroga", "camila.sosa", "julieta.paz",
                  "lucia.ferreyra", "facundo.acosta"],
        "respuestas": [
            ("tomas.quiroga", (19, "22:41"), (
                "Se puede, yo lo hago hace dos años. Lo que me sirvió fue "
                "no anotarme en todas las materias el primer cuatrimestre."
            )),
            ("rocio.villalba", (18, "09:05"), (
                "Coincido. Y avisá en el trabajo con tiempo las fechas de "
                "examen, en muchos convenios hay días por estudio."
            )),
            ("matias.ledesma", (18, "18:30"), (
                "Gracias! Entonces empiezo con menos materias y veo."
            )),
        ],
    },
    {
        "autor": "camila.sosa",
        "categoria": Categoria.INSCRIPCION,
        "titulo": "Inscripción 2027: ¿qué papeles conviene ir juntando?",
        "texto": (
            "Todavía no me decidí por un instituto, pero no quiero que me "
            "corran los tiempos. ¿Qué documentación les pidieron a ustedes "
            "para anotarse?"
        ),
        "momento": (15, "11:27"),
        "votos": ["lucia.ferreyra", "matias.ledesma", "julieta.paz",
                  "nicolas.bravo"],
        "respuestas": [
            ("julieta.paz", (15, "13:02"), (
                "A mí DNI, título secundario o constancia de título en "
                "trámite y fotos carnet. Igual cada lugar pide lo suyo, "
                "fijate en la ficha de la carrera."
            )),
            ("facundo.acosta", (14, "19:48"), (
                "Si debés materias del secundario preguntá hasta cuándo "
                "tenés para entregar el título, eso cambia bastante."
            )),
        ],
    },
    {
        "autor": "lucia.ferreyra",
        "categoria": Categoria.CURSADA,
        "titulo": "¿Alguien más está viendo la Escuela Da Vinci?",
        "texto": (
            "Estoy entre esa y otra más. Me gustaría saber cómo hicieron "
            "para comparar planes de estudio y horarios antes de decidir."
        ),
        "momento": (12, "17:53"),
        "da_vinci": True,
        "votos": ["tomas.quiroga", "camila.sosa", "nicolas.bravo",
                  "facundo.acosta", "matias.ledesma", "rocio.villalba"],
        "respuestas": [
            ("camila.sosa", (12, "19:20"), (
                "Yo también la estoy mirando! Les escribí desde la ficha "
                "de la carrera para sacarme dudas, probá por ahí."
            )),
            ("nicolas.bravo", (11, "10:36"), (
                "Consejo: pedí el plan de estudios de las dos y marcá qué "
                "materias te dan ganas de cursar. A mí me ordenó mucho."
            )),
            ("lucia.ferreyra", (11, "21:09"), (
                "Buenísimo, hoy les mandé la consulta. Gracias a los dos!"
            )),
        ],
    },
    {
        "autor": "facundo.acosta",
        "categoria": Categoria.SALIDA_LABORAL,
        "titulo": "Primer trabajo en programación sin experiencia",
        "texto": (
            "Estoy en segundo año y quiero empezar a buscar algo. ¿Qué "
            "pusieron en el CV cuando todavía no habían trabajado de esto?"
        ),
        "momento": (9, "21:35"),
        "votos": ["tomas.quiroga", "nicolas.bravo", "lucia.ferreyra"],
        "respuestas": [
            ("nicolas.bravo", (8, "08:52"), (
                "Los trabajos prácticos más completos, subidos a GitHub y "
                "con una explicación corta de qué hace cada uno. Dos o tres "
                "bien armados alcanzan."
            )),
            ("tomas.quiroga", (8, "23:11"), (
                "Sumá también si hiciste algo para un conocido, aunque sea "
                "una página simple. Te da tema para hablar en la entrevista."
            )),
        ],
    },
    {
        "autor": "julieta.paz",
        "categoria": Categoria.PROFESORADOS,
        "titulo": "Profesorados: ¿cuándo empezaron las prácticas?",
        "texto": (
            "Estoy en primer año y me contaron cosas muy distintas. "
            "¿En qué momento de la carrera pisaron un aula por primera vez?"
        ),
        "momento": (6, "16:08"),
        "votos": ["rocio.villalba", "camila.sosa"],
        "respuestas": [
            ("rocio.villalba", (6, "20:44"), (
                "En mi caso primero fueron observaciones y después di "
                "clases acompañada. Depende del plan, buscá las materias "
                "que digan práctica docente."
            )),
        ],
    },
    {
        "autor": "camila.sosa",
        "categoria": Categoria.CURSADA,
        "titulo": "Enfermería: ¿cómo llevan el primer año?",
        "texto": (
            "Es mi otra opción y me asusta un poco anatomía. ¿Estudian en "
            "grupo? ¿Cuántas horas le dedican por semana?"
        ),
        "momento": (3, "12:40"),
        "votos": ["julieta.paz", "lucia.ferreyra", "rocio.villalba"],
        "respuestas": [
            ("rocio.villalba", (3, "15:17"), (
                "Mi hermana la cursó y estudiaba con láminas y fichas, un "
                "ratito todos los días. Dejar todo para el final no va."
            )),
            ("matias.ledesma", (2, "19:26"), (
                "Un amigo armó grupo desde la primera semana y dice que "
                "fue lo mejor que hizo."
            )),
        ],
    },
    {
        "autor": "tomas.quiroga",
        "categoria": Categoria.SALIDA_LABORAL,
        "titulo": "¿Siguieron estudiando después de la tecnicatura?",
        "texto": (
            "Me queda poco para recibirme y dudo entre buscar trabajo de "
            "lleno o seguir con una licenciatura. ¿Qué hicieron ustedes?"
        ),
        "momento": (1, "18:22"),
        "votos": ["facundo.acosta", "nicolas.bravo"],
        "respuestas": [
            ("nicolas.bravo", (1, "20:03"), (
                "Trabajé un año y después retomé. Averiguá antes qué "
                "materias te reconocen, porque cambia según el lugar."
            )),
        ],
    },
]

YO = MensajeLead.Remitente.ESTUDIANTE
ELLOS = MensajeLead.Remitente.INSTITUTO

# (remitente, momento, texto). La última de la abierta queda sin leer.
CONVERSACIONES = [
    {
        "usuario": PROTAGONISTA,
        "carrera": "Analista de Sistemas",
        "estado": Lead.Estado.EN_CONVERSACION,
        "mensajes": [
            (YO, (11, "20:58"), (
                "Hola! Me interesa {carrera}. Trabajo a la mañana, "
                "¿me podrían contar cómo es la cursada y cuánto dura?"
            )),
            (ELLOS, (10, "10:15"), (
                "¡Hola, Lucía! Gracias por escribirnos. La carrera dura "
                "{duracion} años y la modalidad es {modalidad}. ¿Querés que "
                "te contemos algo en particular del plan de estudios?"
            )),
            (YO, (10, "13:37"), (
                "Sí, por favor. No programé nunca, ¿hace falta saber algo "
                "antes de empezar?"
            )),
            (ELLOS, (9, "11:04"), (
                "Es una duda muy común. Los requisitos de ingreso están en "
                "la ficha de la carrera, y por nuestros canales oficiales "
                "te confirmamos los turnos y las fechas de inscripción."
            )),
            (YO, (2, "19:12"), (
                "Genial, ya los estuve leyendo. ¿Se puede ir a conocer la "
                "sede antes de anotarse?"
            )),
            (ELLOS, (1, "10:47"), (
                "¡Claro que nos gustaría recibirte! Escribinos por nuestros "
                "canales oficiales y coordinamos día y horario."
            )),
        ],
    },
    {
        "usuario": "camila.sosa",
        "carrera": "Diseño Gráfico",
        "estado": Lead.Estado.CERRADO,
        "mensajes": [
            (YO, (13, "15:21"), (
                "Buenas, quería saber cuántos años son de {carrera} y si "
                "se cursa de forma presencial."
            )),
            (ELLOS, (12, "09:38"), (
                "¡Hola, Camila! Son {duracion} años y la modalidad es "
                "{modalidad}. Cualquier otra duda, quedamos a disposición."
            )),
            (YO, (12, "14:50"), "Perfecto, era eso. Muchas gracias!"),
        ],
    },
]


def correo(usuario):
    return f"{usuario}@{DOMINIO}"


def cuentas():
    """Cuentas cargadas por este módulo."""
    return Usuario.objects.filter(email__endswith=f"@{DOMINIO}")


def respuestas_ajenas():
    """Respuestas de personas reales en las consultas cargadas."""
    return Respuesta.objects.filter(publicacion__autor__in=cuentas()).exclude(
        autor__in=cuentas()
    )


def _fecha(momento):
    dias, hora = momento
    dia = timezone.localdate() - timedelta(days=dias)
    return timezone.make_aware(
        datetime.combine(dia, time.fromisoformat(hora))
    )


def _fechar(objeto, campo, fecha):
    """``auto_now_add`` ignora la fecha al crear: se corrige después."""
    type(objeto).objects.filter(pk=objeto.pk).update(**{campo: fecha})


def _crear_personas():
    personas, nuevas = {}, 0
    for usuario, (nombre, _, dias) in PERSONAS.items():
        alta = _fecha((dias, "12:00"))
        persona = Usuario.objects.filter(email=correo(usuario)).first()
        if persona is None:
            # Sin contraseña utilizable: nadie puede entrar con ellas.
            persona = Usuario.objects.create_user(
                correo(usuario), nombre=nombre, declara_mayor_18=True,
                acepta_terminos_en=alta, fecha_alta=alta, is_active=True,
                verificacion_pendiente=False,
            )
            nuevas += 1
        personas[usuario] = persona
    return personas, nuevas


def _crear_publicacion(datos, personas, instituto):
    autor = datos["autor"]
    fecha = _fecha(datos["momento"])
    publicacion = Publicacion.objects.create(
        autor=personas[autor], tipo=Publicacion.Tipo.CONSULTA,
        categoria=datos["categoria"], relacion=PERSONAS[autor][1],
        titulo=datos["titulo"], texto=datos["texto"],
        instituto=instituto if datos.get("da_vinci") else None,
        estado=Publicacion.Estado.PUBLICADA,
    )
    _fechar(publicacion, "creada_en", fecha)
    for quien, momento, texto in datos["respuestas"]:
        respuesta = Respuesta.objects.create(
            publicacion=publicacion, autor=personas[quien], texto=texto,
            relacion=PERSONAS[quien][1], estado=Respuesta.Estado.PUBLICADA,
        )
        _fechar(respuesta, "creada_en", _fecha(momento))
    for orden, quien in enumerate(datos["votos"], start=1):
        voto = Voto.objects.create(
            publicacion=publicacion, usuario=personas[quien]
        )
        _fechar(voto, "creado_en", min(
            fecha + timedelta(minutes=47 * orden), timezone.now()
        ))


def _elegir_carrera(instituto, preferida):
    carreras = Carrera.objects.filter(
        instituto=instituto, estado=Carrera.Estado.PUBLICADA
    ).order_by("nombre", "pk")
    return (
        carreras.filter(nombre__icontains=preferida).first()
        or carreras.first()
    )


def _datos_de(carrera):
    modalidades = sorted({
        oferta.get_modalidad_display().lower()
        for oferta in carrera.ofertas.all()
    })
    return {
        "carrera": carrera.nombre,
        "duracion": f"{float(carrera.duracion_anios):g}".replace(".", ","),
        "modalidad": " o ".join(modalidades) or "la que figura en la ficha",
    }


def _crear_conversacion(datos, usuario, carrera):
    mensajes = datos["mensajes"]
    inicio = _fecha(mensajes[0][1])
    cerrada = datos["estado"] == Lead.Estado.CERRADO
    lead = Lead.objects.create(
        usuario=usuario, carrera=carrera, estado=datos["estado"],
        consentimiento_en=inicio,
        token_vence_en=_fecha(mensajes[-1][1]) + timedelta(
            days=settings.LEAD_TOKEN_VIGENCIA_DIAS
        ),
        # La abrieron un rato antes de la primera respuesta.
        visto_en=_fecha(mensajes[1][1]) - timedelta(minutes=12),
        cerrado_en=(
            _fecha(mensajes[-1][1]) + timedelta(minutes=5)
            if cerrada else None
        ),
    )
    valores = _datos_de(carrera)
    for indice, (remitente, momento, texto) in enumerate(mensajes):
        fecha = _fecha(momento)
        siguiente = mensajes[indice + 1:indice + 2]
        if siguiente:
            # Lo leyó antes de que siguiera la conversación.
            leido = _fecha(siguiente[0][1]) - timedelta(minutes=3)
        else:
            leido = fecha + timedelta(minutes=4) if cerrada else None
        mensaje = MensajeLead.objects.create(
            lead=lead, remitente_tipo=remitente, leido_en=leido,
            cuerpo=texto.format(**valores),
        )
        _fechar(mensaje, "creado_en", fecha)


def _instituto():
    """Da Vinci, si está cargado, y el motivo si no puede conversar."""
    try:
        instituto = buscar_instituto(INSTITUTO)
    except ErrorCuenta as error:
        return None, str(error)
    if not acepta_leads(instituto):
        return instituto, "no tiene un convenio vigente que reciba consultas."
    if _elegir_carrera(instituto, "") is None:
        return instituto, "no tiene carreras publicadas."
    return instituto, ""


@transaction.atomic
def cargar(password=None):
    """Carga lo que falte; repetirla no duplica nada.

    Con ``password`` la protagonista puede iniciar sesión. Devuelve las
    cantidades creadas y ``aviso`` si no se pudo conversar con Da Vinci.
    """
    personas, nuevas = _crear_personas()
    if password:
        personas[PROTAGONISTA].set_password(password)
        personas[PROTAGONISTA].save(update_fields=["password"])
    instituto, aviso = _instituto()
    publicaciones = conversaciones = 0
    for datos in PUBLICACIONES:
        if datos.get("da_vinci") and instituto is None:
            continue
        if not Publicacion.objects.filter(
            autor=personas[datos["autor"]], titulo=datos["titulo"]
        ).exists():
            _crear_publicacion(datos, personas, instituto)
            publicaciones += 1
    for datos in CONVERSACIONES if not aviso else ():
        usuario = personas[datos["usuario"]]
        if not Lead.objects.filter(
            usuario=usuario, carrera__instituto=instituto
        ).exists():
            carrera = _elegir_carrera(instituto, datos["carrera"])
            _crear_conversacion(datos, usuario, carrera)
            conversaciones += 1
    return {
        "personas": nuevas, "publicaciones": publicaciones,
        "conversaciones": conversaciones, "aviso": aviso,
    }


@transaction.atomic
def quitar():
    """Borra las cuentas cargadas y todo lo que cuelga de ellas.

    Devuelve la cantidad de cuentas borradas.
    """
    # Si alguien usó la sesión de la protagonista, dejó eventos de uso.
    EventoUso.objects.filter(usuario__in=cuentas()).delete()
    _, por_modelo = cuentas().delete()
    return por_modelo.get(Usuario._meta.label, 0)
