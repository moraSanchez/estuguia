package ar.com.estuguia.ui.screens.fichas

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import ar.com.estuguia.data.api.UrlsWeb
import ar.com.estuguia.data.model.CarreraFicha
import ar.com.estuguia.ui.componentes.CargandoPantalla
import ar.com.estuguia.ui.componentes.ErrorCarga
import ar.com.estuguia.ui.componentes.EtiquetaChica
import ar.com.estuguia.ui.componentes.FormaBoton
import ar.com.estuguia.ui.componentes.FormaEtiqueta
import ar.com.estuguia.ui.componentes.FormaTarjeta
import ar.com.estuguia.ui.componentes.InsigniasPopularidad
import ar.com.estuguia.ui.componentes.LocalMensajero
import ar.com.estuguia.ui.componentes.LogoIniciales
import ar.com.estuguia.ui.componentes.NoEncontrada
import ar.com.estuguia.ui.componentes.PiePagina
import ar.com.estuguia.ui.componentes.SubtituloFicha
import ar.com.estuguia.ui.componentes.TarjetaFicha
import ar.com.estuguia.ui.componentes.TituloSeccionFicha
import ar.com.estuguia.ui.formato.EstadoPeriodo
import ar.com.estuguia.ui.formato.estadoPeriodo
import ar.com.estuguia.ui.formato.fechaCorta
import ar.com.estuguia.ui.formato.numeroDecimal
import ar.com.estuguia.ui.formato.rangoInscripcion
import ar.com.estuguia.ui.navigation.LocalNavegacion
import ar.com.estuguia.ui.navigation.Navegacion
import ar.com.estuguia.ui.theme.EstuColores

/** Ficha de carrera (`web/ficha_carrera.html`). */
@Composable
fun FichaCarreraScreen(viewModel: FichaCarreraViewModel = viewModel(factory = FichaCarreraViewModel.Factory)) {
    val estado by viewModel.estado.collectAsStateWithLifecycle()
    val navegacion = LocalNavegacion.current
    val mensajero = LocalMensajero.current

    LaunchedEffect(viewModel) {
        viewModel.avisos.collect { mensajero.mostrar(it.texto, it.tipo) }
    }
    // Al volver (por ejemplo, de cerrar la consulta) la solicitud pudo cambiar.
    LifecycleResumeEffect(viewModel) {
        viewModel.alVolver()
        onPauseOrDispose { }
    }
    // Al volver del login (como `?next=` de la web) se pide la ficha de
    // nuevo, para saber si ya estaba guardada o tenía una solicitud.
    val logueada = navegacion.logueada
    var logueadaAntes by rememberSaveable { mutableStateOf(logueada) }
    LaunchedEffect(logueada) {
        if (logueada && !logueadaAntes) viewModel.recargarSinAviso()
        logueadaAntes = logueada
    }

    when (val carga = estado.carga) {
        Carga.Cargando -> CargandoPantalla()
        Carga.Error -> ErrorCarga(onReintentar = viewModel::cargar)
        Carga.NoEncontrada -> NoEncontrada("No encontramos esta carrera.", onVolver = { navegacion.buscar() })
        is Carga.Lista -> FichaCarrera(
            carrera = carga.dato,
            estado = estado,
            navegacion = navegacion,
            onGuardar = {
                if (navegacion.logueada) viewModel.alternarFavorito() else navegacion.pedirIngreso(MENSAJE_PEDIR_INGRESO)
            },
            formulario = FormularioSolicitud(
                leadActivo = carga.dato.leadActivo,
                consulta = estado.consulta,
                consentimiento = estado.consentimiento,
                enviando = estado.enviando,
                onConsulta = viewModel::cambiarConsulta,
                onConsentimiento = viewModel::cambiarConsentimiento,
                onEnviar = {
                    if (navegacion.logueada) {
                        viewModel.solicitarInformacion()
                    } else {
                        navegacion.pedirIngreso(MENSAJE_PEDIR_INGRESO)
                    }
                },
            ),
        )
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun FichaCarrera(
    carrera: CarreraFicha,
    estado: FichaCarreraUiState,
    navegacion: Navegacion,
    onGuardar: () -> Unit,
    formulario: FormularioSolicitud,
) {
    val contexto = LocalContext.current
    val uri = LocalUriHandler.current
    Column(
        Modifier
            .fillMaxSize()
            .background(EstuColores.FondoIndigoSuave)
            .verticalScroll(rememberScrollState()),
    ) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(24.dp)) {
            // Encabezado.
            TarjetaFicha {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                    LogoIniciales(carrera.instituto.nombre)
                    Column(Modifier.weight(1f)) {
                        Text(
                            "${carrera.instituto.gestionNombre} · ${carrera.area.nombre}".uppercase(),
                            style = estiloFicha(10, FontWeight.Bold).copy(letterSpacing = 0.5.sp),
                            color = EstuColores.Brand700,
                            modifier = Modifier
                                .background(EstuColores.Brand50, FormaEtiqueta)
                                .padding(horizontal = 10.dp, vertical = 4.dp),
                        )
                        Text(
                            carrera.nombre,
                            style = estiloFicha(20, FontWeight.Black, 1.25f).copy(letterSpacing = (-0.5).sp),
                            color = EstuColores.Gray900,
                            modifier = Modifier.padding(top = 4.dp),
                        )
                        Text(
                            carrera.instituto.nombre,
                            style = estiloFicha(12, FontWeight.SemiBold),
                            color = EstuColores.Gray500,
                            modifier = Modifier.clickable { navegacion.fichaInstituto(carrera.instituto.id) },
                        )
                        Text(
                            "Título: ${carrera.titulo} · ${numeroDecimal(carrera.duracionAnios)} años",
                            style = estiloFicha(12),
                            color = EstuColores.Gray400,
                            modifier = Modifier.padding(top = 2.dp),
                        )
                    }
                }
                Row(Modifier.padding(top = 16.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    BotonGuardar(carrera.esFavorita, estado.guardando, onGuardar)
                    BotonCabecera(
                        texto = "Compartir",
                        onClick = {
                            compartir(
                                contexto,
                                "${carrera.nombre} — ${carrera.instituto.nombre} | ESTUGUIA",
                                UrlsWeb.fichaCarrera(carrera.id),
                            )
                        },
                        icono = { Text("🔗", style = estiloFicha(12)) },
                    )
                }
            }

            if (carrera.insigniaGuardada || carrera.insigniaTendencia) {
                InsigniasPopularidad(carrera.insigniaGuardada, carrera.insigniaTendencia)
            }

            if (carrera.pendienteDeActualizacion) {
                Text(
                    "⏳ Información pendiente de actualización. Confirmá los datos con el instituto.",
                    style = estiloFicha(12, FontWeight.SemiBold),
                    color = EstuColores.Amber800,
                    modifier = Modifier
                        .fillMaxWidth()
                        .background(EstuColores.Amber50, FormaBoton)
                        .border(1.dp, EstuColores.Amber200, FormaBoton)
                        .padding(12.dp),
                )
            }

            // Sedes, modalidad y turnos.
            TarjetaFicha {
                TituloSeccionFicha("Sedes, modalidad y turnos", Modifier.padding(bottom = 16.dp))
                Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    if (carrera.ofertas.isEmpty()) {
                        Text(
                            "Todavía no hay sedes cargadas para esta carrera.",
                            style = estiloFicha(12, FontWeight.Normal),
                            color = EstuColores.Gray400,
                        )
                    }
                    carrera.ofertas.forEach { oferta ->
                        CajaGris {
                            DatoFicha(
                                "Sede",
                                oferta.sede.direccion,
                                "${oferta.sede.localidad.nombre}, ${oferta.sede.localidad.partido}",
                            )
                            DatoFicha("Cursada", oferta.modalidadNombre)
                            DatoFicha(
                                "Turnos disponibles",
                                oferta.turnos.ifBlank { "A confirmar" }.replaceFirstChar { it.uppercase() },
                            )
                        }
                    }
                }
            }

            // Fechas de inscripción.
            Column(
                Modifier
                    .fillMaxWidth()
                    .background(EstuColores.Amber50.copy(alpha = 0.6f), FormaTarjeta)
                    .border(1.dp, EstuColores.Amber200.copy(alpha = 0.7f), FormaTarjeta)
                    .padding(24.dp),
            ) {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("📢", style = estiloFicha(18))
                    TituloSeccionFicha("Fechas de inscripción", color = EstuColores.Amber800)
                }
                Column(Modifier.padding(top = 12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    if (carrera.periodosInscripcion.isEmpty()) {
                        Text(
                            "Todavía no hay fechas confirmadas. Consultá con el instituto.",
                            style = estiloFicha(12),
                            color = EstuColores.Amber900,
                        )
                    }
                    carrera.periodosInscripcion.forEach { periodo ->
                        FlowRow(
                            horizontalArrangement = Arrangement.spacedBy(8.dp),
                            verticalArrangement = Arrangement.spacedBy(4.dp),
                            itemVerticalAlignment = Alignment.CenterVertically,
                        ) {
                            Text(
                                "Ciclo ${periodo.cicloLectivo}:",
                                style = estiloFicha(12, FontWeight.Bold, 1.625f),
                                color = EstuColores.Amber900,
                            )
                            Text(
                                rangoInscripcion(periodo.fechaInicio, periodo.fechaFin),
                                style = estiloFicha(12, alto = 1.625f),
                                color = EstuColores.Amber900,
                            )
                            when (estadoPeriodo(periodo.fechaInicio, periodo.fechaFin)) {
                                EstadoPeriodo.Abierta -> EtiquetaChica(
                                    "ABIERTA",
                                    EstuColores.Emerald100,
                                    EstuColores.Emerald700,
                                    peso = FontWeight.Bold,
                                )
                                EstadoPeriodo.Proximamente -> EtiquetaChica(
                                    "PRÓXIMAMENTE",
                                    Color.White,
                                    EstuColores.Amber700,
                                    peso = FontWeight.Bold,
                                    modifier = Modifier.border(1.dp, EstuColores.Amber200, FormaEtiqueta),
                                )
                                EstadoPeriodo.Cerrada -> Unit
                            }
                            Text(
                                "Fuente: ${periodo.fuente.tipoNombre}",
                                style = estiloFicha(10, FontWeight.Normal),
                                color = EstuColores.Amber700.copy(alpha = 0.8f),
                            )
                        }
                    }
                }
            }

            // Requisitos.
            TarjetaFicha {
                TituloSeccionFicha("Requisitos de ingreso", Modifier.padding(bottom = 16.dp))
                Text(
                    carrera.requisitos.ifBlank { "Consultá los requisitos con el instituto." },
                    style = estiloFicha(12, alto = 1.625f),
                    color = EstuColores.Gray600,
                )
            }

            ContactoInstituto(carrera.instituto, carrera.aceptaLeads, navegacion, formulario)

            IndicadorInteres("Interés en esta carrera", "guardaron esta carrera", carrera.interesados, carrera.umbral)

            // Fuente y verificación (RF05).
            TarjetaFicha {
                Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    SubtituloFicha("Fuente del dato")
                    Text(carrera.fuente.tipoNombre, style = estiloFicha(12), color = EstuColores.Gray600)
                    val documento = carrera.fuente.urlODocumento
                    if (documento.startsWith("http")) {
                        Text(
                            documento,
                            style = estiloFicha(11, FontWeight.Bold),
                            color = EstuColores.Brand600,
                            modifier = Modifier.clickable { runCatching { uri.openUri(documento) } },
                        )
                    } else {
                        Text(documento, style = estiloFicha(11, FontWeight.Normal), color = EstuColores.Gray400)
                    }
                    Text(
                        "Obtenido el ${fechaCorta(carrera.fuente.fechaObtencion)}",
                        style = estiloFicha(11, FontWeight.Normal),
                        color = EstuColores.Gray400,
                    )
                    Text(
                        if (carrera.verificadoEn != null) {
                            "Última verificación: ${fechaCorta(carrera.verificadoEn)}"
                        } else {
                            "Sin verificar todavía"
                        },
                        style = estiloFicha(11, FontWeight.SemiBold),
                        color = if (carrera.pendienteDeActualizacion) EstuColores.Amber700 else EstuColores.Emerald700,
                    )
                }
            }
        }
        PiePagina()
    }
}
