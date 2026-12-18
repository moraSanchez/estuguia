package ar.com.estuguia.ui.screens.fichas

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import ar.com.estuguia.data.api.UrlsWeb
import ar.com.estuguia.data.model.InstitutoFicha
import ar.com.estuguia.ui.componentes.CargandoPantalla
import ar.com.estuguia.ui.componentes.ErrorCarga
import ar.com.estuguia.ui.componentes.FormaCaja
import ar.com.estuguia.ui.componentes.FormaEtiqueta
import ar.com.estuguia.ui.componentes.LogoIniciales
import ar.com.estuguia.ui.componentes.NoEncontrada
import ar.com.estuguia.ui.componentes.PiePagina
import ar.com.estuguia.ui.componentes.SubtituloFicha
import ar.com.estuguia.ui.componentes.TarjetaFicha
import ar.com.estuguia.ui.componentes.TituloSeccionFicha
import ar.com.estuguia.ui.formato.fechaCorta
import ar.com.estuguia.ui.formato.numeroDecimal
import ar.com.estuguia.ui.navigation.LocalNavegacion
import ar.com.estuguia.ui.navigation.Navegacion
import ar.com.estuguia.ui.theme.EstuColores

/** Ficha de instituto (`web/ficha_instituto.html`). */
@Composable
fun FichaInstitutoScreen(viewModel: FichaInstitutoViewModel = viewModel(factory = FichaInstitutoViewModel.Factory)) {
    val carga by viewModel.carga.collectAsStateWithLifecycle()
    val navegacion = LocalNavegacion.current
    when (val estado = carga) {
        Carga.Cargando -> CargandoPantalla()
        Carga.Error -> ErrorCarga(onReintentar = viewModel::cargar)
        Carga.NoEncontrada -> NoEncontrada("No encontramos este instituto.", onVolver = { navegacion.buscar() })
        is Carga.Lista -> FichaInstituto(estado.dato, navegacion)
    }
}

@Composable
private fun FichaInstituto(instituto: InstitutoFicha, navegacion: Navegacion) {
    val contexto = LocalContext.current
    Column(
        Modifier
            .fillMaxSize()
            .background(EstuColores.FondoIndigoSuave)
            .verticalScroll(rememberScrollState()),
    ) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(24.dp)) {
            TarjetaFicha {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                    LogoIniciales(instituto.nombre)
                    Column(Modifier.weight(1f)) {
                        val gestion = "Gestión ${instituto.gestionNombre.lowercase()}" +
                            if (instituto.convenioActivo) " · Con convenio" else ""
                        Text(
                            gestion.uppercase(),
                            style = estiloFicha(10, FontWeight.Bold).copy(letterSpacing = 0.5.sp),
                            color = EstuColores.Brand700,
                            modifier = Modifier
                                .background(EstuColores.Brand50, FormaEtiqueta)
                                .padding(horizontal = 10.dp, vertical = 4.dp),
                        )
                        Text(
                            instituto.nombre,
                            style = estiloFicha(20, FontWeight.Black, 1.25f).copy(letterSpacing = (-0.5).sp),
                            color = EstuColores.Gray900,
                            modifier = Modifier.padding(top = 4.dp),
                        )
                        val localidades = instituto.sedes.map { it.localidad.nombre }.distinct().sorted()
                        if (localidades.isNotEmpty()) {
                            Text(localidades.joinToString(" · "), style = estiloFicha(12), color = EstuColores.Gray400)
                        }
                    }
                }
                Row(Modifier.padding(top = 16.dp)) {
                    BotonCabecera(
                        texto = "Compartir",
                        onClick = {
                            compartir(contexto, "${instituto.nombre} | ESTUGUIA", UrlsWeb.fichaInstituto(instituto.id))
                        },
                        icono = { Text("🔗", style = estiloFicha(12)) },
                    )
                }
            }

            TarjetaFicha {
                TituloSeccionFicha("Carreras disponibles", Modifier.padding(bottom = 16.dp))
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    instituto.carreras.forEach { carrera ->
                        Row(
                            Modifier
                                .fillMaxWidth()
                                .background(EstuColores.Gray50, FormaCaja)
                                .border(1.dp, EstuColores.Gray200, FormaCaja)
                                .clickable { navegacion.fichaCarrera(carrera.id) }
                                .padding(12.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(8.dp),
                        ) {
                            Column(Modifier.weight(1f)) {
                                Text(carrera.nombre, style = estiloFicha(12, FontWeight.Bold), color = EstuColores.Gray800)
                                Text(
                                    "Duración: ${numeroDecimal(carrera.duracionAnios)} años • ${carrera.titulo} • " +
                                        carrera.area.nombre,
                                    style = estiloFicha(10),
                                    color = EstuColores.Gray400,
                                    modifier = Modifier.padding(top = 2.dp),
                                )
                            }
                            Text("➔", style = estiloFicha(14, FontWeight.Bold), color = EstuColores.Brand600)
                        }
                    }
                }
            }

            TarjetaFicha {
                TituloSeccionFicha("Sedes", Modifier.padding(bottom = 16.dp))
                Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    if (instituto.sedes.isEmpty()) {
                        Text("Todavía no hay sedes cargadas.", style = estiloFicha(12, FontWeight.Normal), color = EstuColores.Gray400)
                    }
                    instituto.sedes.forEach { sede ->
                        CajaGris {
                            Column {
                                Text(sede.direccion, style = estiloFicha(14, FontWeight.Bold), color = EstuColores.Gray700)
                                Text(
                                    "${sede.localidad.nombre}, ${sede.localidad.partido}",
                                    style = estiloFicha(11),
                                    color = EstuColores.Gray400,
                                )
                            }
                        }
                    }
                }
            }

            ContactoInstituto(instituto.contacto, instituto.aceptaLeads, navegacion)

            IndicadorInteres(
                "Interés en este instituto",
                "guardaron carreras de este instituto",
                instituto.interesados,
                instituto.umbral,
                siempre = true,
            )

            TarjetaFicha {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    SubtituloFicha("Verificación")
                    if (instituto.cue.isNotBlank()) {
                        Text("CUE: ${instituto.cue}", style = estiloFicha(11, FontWeight.Normal), color = EstuColores.Gray500)
                    }
                    Text(
                        if (instituto.verificadoEn != null) {
                            "Última verificación: ${fechaCorta(instituto.verificadoEn)}"
                        } else {
                            "Datos del instituto sin verificar todavía"
                        },
                        style = estiloFicha(11, FontWeight.SemiBold),
                        color = if (instituto.verificadoEn != null) EstuColores.Emerald700 else EstuColores.Amber700,
                    )
                }
            }
        }
        PiePagina()
    }
}
