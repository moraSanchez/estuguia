"""Test vocacional RIASEC para la app (RF07, RF08, RF21).

Mismo flujo que ``web/views_test.py``: el puntaje lo calcula el servidor
con reglas fijas y la IA solo redacta la devolución.

Requiere sesión, como en la web: el resultado queda en el historial.
"""
from urllib.parse import quote

from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from django.conf import settings
from django.http import Http404

from apps.vocacional import selectors, services
from apps.vocacional.ia.contexto import MODALIDADES, TURNOS

from .serializers import (
    CuestionarioSerializer,
    RegeneracionSerializer,
    RespuestasTestSerializer,
    ResultadoHistorialSerializer,
    ResultadoTestSerializer,
)

ETIQUETA = ["Test vocacional"]

ERROR_400 = OpenApiResponse(
    description="`{detail, code}` con el mensaje para mostrar."
)


def _error(mensaje, codigo):
    return Response({"detail": mensaje, "code": codigo},
                    status=status.HTTP_400_BAD_REQUEST)


def orientacion_whatsapp():
    """Enlace wa.me con el mensaje precargado (número desde el .env)."""
    numero = "".join(c for c in settings.ORIENTACION_WHATSAPP if c.isdigit())
    return f"https://wa.me/{numero}?text={quote(settings.ORIENTACION_MENSAJE)}"


def _test_guardado(request, resultado):
    datos = selectors.resultado_para_mostrar(
        selectors.puntajes_de(resultado), resultado.devolucion_ia,
        selectors.preferencias_guardadas(resultado),
    )
    return {
        "id": resultado.pk,
        "fecha": resultado.fecha,
        "guardado": True,
        "puede_regenerar": not datos["es_ia"],
        "ia_restantes": services.consultas_ia_restantes(request.user, ""),
        "whatsapp_orientacion": orientacion_whatsapp(),
        "resultado": datos,
    }


class CuestionarioView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=ETIQUETA,
        summary="Cuestionario del test",
        description="Preguntas en bloques de 4, escala de 1 a 5, opciones "
                    "de cursada y cupo de devoluciones con IA de hoy.",
        responses=CuestionarioSerializer,
    )
    def get(self, request):
        version, preguntas = selectors.preguntas_test()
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
            "ia_restantes": services.consultas_ia_restantes(
                request.user, ""
            ),
            "limite_ia": settings.IA_LIMITE_TESTS_DIARIOS,
            "whatsapp_orientacion": orientacion_whatsapp(),
        }
        return Response(CuestionarioSerializer(datos).data)


class ResponderView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=ETIQUETA,
        summary="Responder el test y obtener el resultado",
        description=(
            "Calcula el puntaje con reglas fijas y arma la devolución (con "
            "IA si queda cupo) y lo guarda en el historial. 400 "
            "`cuestionario_actualizado` o `faltan_respuestas`."
        ),
        request=RespuestasTestSerializer,
        responses={201: ResultadoTestSerializer, 400: ERROR_400},
    )
    def post(self, request):
        entrada = RespuestasTestSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        datos = dict(entrada.validated_data)
        try:
            *_, resultado = services.responder_test(
                request.user, "", version=datos.pop("version"),
                valores=datos.pop("respuestas"), preferencias=datos,
            )
        except services.ErrorTest as error:
            return _error(error.mensaje, error.codigo)
        cuerpo = _test_guardado(request, resultado)
        return Response(ResultadoTestSerializer(cuerpo).data,
                        status=status.HTTP_201_CREATED)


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
