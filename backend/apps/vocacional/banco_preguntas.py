"""Banco de preguntas RIASEC del test vocacional (versión 1).

24 actividades, 4 por dimensión de Holland. Se responden en escala de 1
(nada) a 5 (mucho) a la consigna "¿Cuánto te gustaría…?". Están
intercaladas para que no aparezcan juntas las de una misma dimensión.

Para cambiar el cuestionario se crea una versión nueva (no se editan las
preguntas de una versión con respuestas guardadas).
"""

VERSION_ACTUAL = 1

PREGUNTAS = [
    ("R", "Armar, reparar o instalar equipos, muebles o instalaciones"),
    ("I", "Investigar por qué pasan las cosas hasta entenderlas a fondo"),
    ("A", "Diseñar algo visual con tu propio estilo (un logo, un espacio, "
          "una prenda)"),
    ("S", "Explicarle un tema a alguien hasta que lo entienda"),
    ("E", "Organizar un evento o un proyecto y coordinar a otras personas"),
    ("C", "Llevar registros ordenados de datos, gastos o inventarios"),

    ("R", "Trabajar con las manos en un taller, una cocina o al aire libre"),
    ("I", "Resolver problemas de lógica, de matemática o de programación"),
    ("A", "Escribir, actuar, tocar música o crear contenido para redes"),
    ("S", "Cuidar o acompañar a personas que necesitan ayuda"),
    ("E", "Convencer a otras personas de una idea o vender un producto"),
    ("C", "Seguir procedimientos claros para que todo quede prolijo y sin "
          "errores"),

    ("R", "Manejar herramientas, máquinas o instrumentos técnicos"),
    ("I", "Hacer experimentos o analizar datos para sacar conclusiones"),
    ("A", "Imaginar ideas originales para contar una historia o un mensaje"),
    ("S", "Escuchar a alguien y ayudarlo a resolver una situación personal"),
    ("E", "Emprender un negocio propio y tomar decisiones con riesgo"),
    ("C", "Completar trámites, planillas y documentación con precisión"),

    ("R", "Hacer tareas físicas o prácticas en lugar de estar sentado/a "
          "frente a un escritorio"),
    ("I", "Leer o mirar contenidos de ciencia, tecnología o salud por "
          "curiosidad"),
    ("A", "Decorar, fotografiar o editar imágenes y videos"),
    ("S", "Trabajar en equipo en proyectos que mejoren la vida de tu "
          "comunidad"),
    ("E", "Liderar un grupo y hacerte cargo de los resultados"),
    ("C", "Planificar y controlar un presupuesto o una agenda con "
          "detalle"),
]
