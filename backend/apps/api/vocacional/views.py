"""Test vocacional RIASEC para la app (RF07, RF08, RF21).

Mismo flujo que ``web/views_test.py``: el puntaje lo calcula el servidor
con reglas fijas y la IA solo redacta la devolución.

- Con sesión iniciada, el resultado queda en el historial.
- Sin sesión, el resultado no se guarda en la base: se devuelve con una
  ``ficha`` firmada que la app guarda en el teléfono (como la sesión del
  navegador en la web) y que sirve para regenerar el análisis. Como está
  firmada, el puntaje no se puede alterar.
- El cupo diario de IA sin sesión se cuenta por el identificador anónimo
  del dispositivo (encabezado ``X-Dispositivo``), que no identifica a la
  persona.
"""
import re
from urllib.parse import quote

from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
)
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from django.conf import settings
from django.core import signing
from django.http import Http404
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from apps.vocacional import selectors, services
from apps.vocacional.ia.contexto import MODALIDADES, TURNOS

from .serializers import (
    CuestionarioSerializer,
    FichaInvitadaSerializer,
    RegeneracionSerializer,
    RespuestasTestSerializer,
    ResultadoHistorialSerializer,
    ResultadoTestSerializer,
)

ETIQUETA = ["Test vocacional"]
SAL_FICHA = "estuguia.api.test.invitada"
ENCABEZADO = "X-Dispositivo"
_DISPOSITIVO = re.compile(r"^[A-Za-z0-9-]{16,60}$")

PARAMETRO_DISPOSITIVO = OpenApiParameter(
    name=ENCABEZADO, location=OpenApiParameter.HEADER, required=False,
    description="Identificador anónimo del dispositivo (UUID). Obligatorio "
                "sin sesión: cuenta el cupo diario de IA.",
)
ERROR_400 = OpenApiResponse(
    description="`{detail, code}` con el mensaje para mostrar."
)


def _error(mensaje, codigo):
    return Response({"detail": mensaje, "code": codigo},
                    status=status.HTTP_400_BAD_REQUEST)


def _sesion(request):
    """Clave para el cupo de IA sin sesión ("" si no vino o no es válida)."""
    if request.user.is_authenticated:
        return ""
    valor = request.headers.get(ENCABEZADO, "")
    return f"app-{valor}" if _DISPOSITIVO.match(valor) else ""


def orientacion_whatsapp():
    """Enlace wa.me con el mensaje precargado (número desde el .env)."""
    numero = "".join(c for c in settings.ORIENTACION_WHATSAPP if c.isdigit())
    return f"https://wa.me/{numero}?text={quote(settings.ORIENTACION_MENSAJE)}"


def _ficha(fecha, puntajes, devolucion_json, preferencias):
    return signing.dumps(
        {"fecha": fecha.isoformat(), "puntajes": puntajes,
         "devolucion": devolucion_json, "preferencias": preferencias},
        salt=SAL_FICHA, compress=True,
    )


def _test(request, sesion, *, id, fecha, puntajes, devolucion_json,
          preferencias, ficha=None):
    resultado = selectors.resultado_para_mostrar(
        puntajes, devolucion_json, preferencias
    )
    datos = {
        "id": id,
        "fecha": fecha,
        "guardado": id is not None,
        "ficha": ficha,
        "puede_regenerar": not resultado["es_ia"],
        "ia_restantes": services.consultas_ia_restantes(request.user,
                                                        sesion),
        "whatsapp_orientacion": orientacion_whatsapp(),
        "resultado": resultado,
    }
    return datos


def _test_guardado(request, resultado):
    return _test(
        request, "", id=resultado.pk, fecha=resultado.fecha,
        puntajes=selectors.puntajes_de(resultado),
        devolucion_json=resultado.devolucion_ia,
        preferencias=selectors.preferencias_guardadas(resultado),
    )


class CuestionarioView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        tags=ETIQUETA,
        summary="Cuestionario del test",
        description="Preguntas en bloques de 4, escala de 1 a 5, opciones "
                    "de cursada y cupo de devoluciones con IA de hoy.",
        parameters=[PARAMETRO_DISPOSITIVO],
        responses=CuestionarioSerializer,
    )
    def get(self, request):
        version, preguntas = selectors.preguntas_test()
        sesion = _sesion(request)
        if request.user.is_authenticated or sesion:
            restantes = services.consultas_ia_restantes(request.user, sesion)
        else:
            restantes = settings.IA_LIMITE_TESTS_DIARIOS
        datos = {
            "version": version,
            "total": len(preguntas),
            "bloques": [
                [{"indice": i, "texto": texto} for i, texto in bloque]
                for bloque in selectors.bloques_de(preguntas)
            ],
            "escala": [{"valor": v, "etiqueta": e}
                       for v, e in selectors.OPCIONES_ESCALA],
            "turnos": [{"valor": v, "etiqueta": e} for v, e in TURNOS],
            "modalidades": [{"valor": v, "etiqueta": e}
                            for v, e in MODALIDADES],
            "ia_restantes": restantes,
            "limite_ia": settings.IA_LIMITE_TESTS_DIARIOS,
            "whatsapp_orientacion": orientacion_whatsapp(),
        }
        return Response(CuestionarioSerializer(datos).data)


class ResponderView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        tags=ETIQUETA,
        summary="Responder el test y obtener el resultado",
        description=(
            "Calcula el puntaje con reglas fijas y arma la devolución (con "
            "IA si queda cupo). Con sesión lo guarda en el historial; sin "
            "sesión devuelve `ficha`. 400 `cuestionario_actualizado`, "
            "`faltan_respuestas` o `sin_dispositivo`."
        ),
        parameters=[PARAMETRO_DISPOSITIVO],
        request=RespuestasTestSerializer,
        responses={201: ResultadoTestSerializer, 400: ERROR_400},
    )
    def post(self, request):
        entrada = RespuestasTestSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        datos = dict(entrada.validated_data)
        sesion = _sesion(request)
        if not request.user.is_authenticated and not sesion:
            return _error("Falta el identificador del dispositivo.",
                          "sin_dispositivo")
        try:
            puntajes, preferencias, devolucion, resultado = (
                services.responder_test(
                    request.user, sesion, version=datos.pop("version"),
                    valores=datos.pop("respuestas"), preferencias=datos,
                )
            )
        except services.ErrorTest as error:
            return _error(error.mensaje, error.codigo)
        if resultado is not None:
            cuerpo = _test_guardado(request, resultado)
        else:
            fecha = timezone.now()
            cuerpo = _test(
                request, sesion, id=None, fecha=fecha, puntajes=puntajes,
                devolucion_json=devolucion.a_json(),
                preferencias=preferencias,
                ficha=_ficha(fecha, puntajes, devolucion.a_json(),
                             preferencias),
            )
        return Response(ResultadoTestSerializer(cuerpo).data,
                        status=status.HTTP_201_CREATED)


class RegenerarInvitadaView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        tags=ETIQUETA,
        summary="Regenerar con IA el último resultado sin sesión",
        description="Recibe la `ficha` del resultado y devuelve una nueva "
                    "si se regeneró. 400 `ficha_invalida` o "
                    "`sin_dispositivo`.",
        parameters=[PARAMETRO_DISPOSITIVO],
        request=FichaInvitadaSerializer,
        responses={200: RegeneracionSerializer, 400: ERROR_400},
    )
    def post(self, request):
        entrada = FichaInvitadaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        sesion = _sesion(request)
        if not request.user.is_authenticated and not sesion:
            return _error("Falta el identificador del dispositivo.",
                          "sin_dispositivo")
        try:
            datos = signing.loads(entrada.validated_data["ficha"],
                                  salt=SAL_FICHA)
            fecha = parse_datetime(datos["fecha"])
            puntajes = datos["puntajes"]
            devolucion = datos["devolucion"]
            preferencias = datos["preferencias"]
        except (signing.BadSignature, KeyError, TypeError, ValueError):
            return _error("No pudimos leer tu resultado. Hacé el test de "
                          "nuevo.", "ficha_invalida")
        nueva, mensaje, tipo = services.regenerar_devolucion(
            request.user, sesion, puntajes, devolucion, preferencias
        )
        if nueva:
            devolucion = nueva
        test = _test(
            request, sesion, id=None, fecha=fecha, puntajes=puntajes,
            devolucion_json=devolucion, preferencias=preferencias,
            ficha=_ficha(fecha, puntajes, devolucion, preferencias),
        )
        return Response(RegeneracionSerializer({
            "regenerado": bool(nueva), "mensaje": mensaje, "tipo": tipo,
            "test": test,
        }).data)


class _ResultadosView(APIView):
    permission_classes = [IsAuthenticated]

    def resultado(self, request, pk):
        resultado = selectors.resultado_de(request.user, pk)
        if resultado is None:
            raise Http404("Resultado no encontrado.")
        return resultado


class HistorialView(_ResultadosView):
    @extend_schema(
        tags=ETIQUETA,
        summary="Mis resultados del test",
        description="Los 20 más recientes, para el perfil.",
        responses=ResultadoHistorialSerializer(many=True),
    )
    def get(self, request):
        resultados = selectors.historial_resumido(request.user)
        return Response(
            ResultadoHistorialSerializer(resultados, many=True).data
        )


class ResultadoView(_ResultadosView):
    @extend_schema(
        tags=ETIQUETA,
        summary="Un resultado de mi historial",
        responses={200: ResultadoTestSerializer, 404: None},
    )
    def get(self, request, pk):
        test = _test_guardado(request, self.resultado(request, pk))
        return Response(ResultadoTestSerializer(test).data)

    @extend_schema(
        tags=ETIQUETA,
        summary="Borrar un resultado",
        description="Borra el resultado, con las respuestas y la "
                    "devolución.",
        responses={204: None, 404: None},
    )
    def delete(self, request, pk):
        services.borrar_resultado(self.resultado(request, pk))
        return Response(status=status.HTTP_204_NO_CONTENT)


class RegenerarView(_ResultadosView):
    @extend_schema(
        tags=ETIQUETA,
        summary="Regenerar con IA un resultado de mi historial",
        description="Mismas áreas y carreras; el puntaje no cambia.",
        request=None,
        responses={200: RegeneracionSerializer, 404: None},
    )
    def post(self, request, pk):
        resultado = self.resultado(request, pk)
        nueva, mensaje, tipo = services.regenerar_devolucion(
            request.user, "", selectors.puntajes_de(resultado),
            resultado.devolucion_ia,
            selectors.preferencias_guardadas(resultado),
        )
        if nueva:
            services.actualizar_devolucion(resultado, nueva)
        return Response(RegeneracionSerializer({
            "regenerado": bool(nueva), "mensaje": mensaje, "tipo": tipo,
            "test": _test_guardado(request, resultado),
        }).data)
