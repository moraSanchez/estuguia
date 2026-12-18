package ar.com.estuguia.ui.screens.perfil

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.AccountCircle
import androidx.compose.material.icons.outlined.CheckCircleOutline
import androidx.compose.material.icons.outlined.ChatBubbleOutline
import androidx.compose.material.icons.outlined.ChevronRight
import androidx.compose.material.icons.outlined.DeleteOutline
import androidx.compose.material.icons.outlined.Download
import androidx.compose.material.icons.outlined.ErrorOutline
import androidx.compose.material.icons.outlined.ExpandMore
import androidx.compose.material.icons.outlined.Explore
import androidx.compose.material.icons.outlined.FavoriteBorder
import androidx.compose.material.icons.outlined.FileUpload
import androidx.compose.material.icons.outlined.Key
import androidx.compose.material.icons.outlined.PhotoCamera
import androidx.compose.material.icons.outlined.Save
import androidx.compose.material.icons.outlined.TableChart
import androidx.compose.material.icons.outlined.VerifiedUser
import androidx.compose.material.icons.outlined.Visibility
import androidx.compose.material.icons.outlined.VisibilityOff
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CheckboxDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import ar.com.estuguia.data.model.Localidad
import ar.com.estuguia.data.model.OpcionesPerfil
import ar.com.estuguia.data.model.PerfilResumen
import ar.com.estuguia.data.model.ResultadoHistorial
import ar.com.estuguia.ui.componentes.AvatarUsuario
import ar.com.estuguia.ui.componentes.BotonPrincipal
import ar.com.estuguia.ui.componentes.CampoTexto
import ar.com.estuguia.ui.componentes.CargandoPantalla
import ar.com.estuguia.ui.componentes.DegradePrincipal
import ar.com.estuguia.ui.componentes.DialogoConfirmar
import ar.com.estuguia.ui.componentes.DocumentoLegal
import ar.com.estuguia.ui.componentes.ErrorCarga
import ar.com.estuguia.ui.componentes.InvitacionCuenta
import ar.com.estuguia.ui.componentes.LocalMensajero
import ar.com.estuguia.ui.componentes.ModalLegal
import ar.com.estuguia.ui.componentes.PantallaPestana
import ar.com.estuguia.ui.componentes.PiePagina
import ar.com.estuguia.ui.componentes.TipoMensaje
import ar.com.estuguia.ui.componentes.coloresCampo
import ar.com.estuguia.ui.componentes.fondoCielo
import ar.com.estuguia.ui.formato.fechaHoraDosDigitos
import ar.com.estuguia.ui.navigation.LocalNavegacion
import ar.com.estuguia.ui.screens.favoritos.estilo
import ar.com.estuguia.ui.screens.favoritos.estiloDisplay
import ar.com.estuguia.ui.theme.EstiloEtiquetaCampo
import ar.com.estuguia.ui.theme.EstuColores

/** «Mi perfil» (`web/cuenta/perfil.html`). */
@Composable
fun PerfilScreen(
    onIniciarSesion: () -> Unit,
    onCrearCuenta: () -> Unit,
    viewModel: PerfilViewModel = viewModel(factory = PerfilViewModel.Factory),
) {
    val estado by viewModel.estado.collectAsStateWithLifecycle()
    val navegacion = LocalNavegacion.current
    val mensajero = LocalMensajero.current

    LaunchedEffect(viewModel) {
        viewModel.eventos.collect { evento ->
            when (evento) {
                is EventoPerfil.Mensaje -> mensajero.mostrar(evento.aviso.texto, evento.aviso.tipo)
                EventoPerfil.CuentaEliminada -> {
                    navegacion.inicio()
                    mensajero.mostrar(CUENTA_ELIMINADA, TipoMensaje.Exito)
                }
            }
        }
    }
    LifecycleResumeEffect(viewModel) {
        viewModel.alVolver()
        onPauseOrDispose { }
    }

    val perfil = estado.perfil
    val opciones = estado.opciones
    when {
        !estado.listo -> Unit
        !estado.logueada -> PantallaPestana {
            InvitacionCuenta(
                icono = Icons.Outlined.AccountCircle,
                titulo = "Todavía no iniciaste sesión",
                texto = "Con una cuenta podés hacer el test vocacional, guardar carreras " +
                    "favoritas y pedir información a los institutos.",
                onIniciarSesion = onIniciarSesion,
                onCrearCuenta = onCrearCuenta,
            )
        }
        perfil != null && opciones != null -> Perfil(estado, perfil, opciones, viewModel)
        estado.error -> ErrorCarga(onReintentar = viewModel::cargar)
        else -> CargandoPantalla()
    }

    estado.confirmarBorrar?.let {
        DialogoConfirmar(CONFIRMAR_BORRAR_RESULTADO, onAceptar = viewModel::borrar, onCancelar = viewModel::cancelarBorrar)
    }
    if (estado.confirmarEliminar) {
        DialogoConfirmar(CONFIRMAR_ELIMINAR, onAceptar = viewModel::eliminar, onCancelar = viewModel::cancelarEliminar)
    }
}

@Composable
private fun Perfil(estado: PerfilUiState, perfil: PerfilResumen, opciones: OpcionesPerfil, viewModel: PerfilViewModel) {
    val navegacion = LocalNavegacion.current
    val elegirFoto = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia()) {
        viewModel.elegirFoto(it)
    }
    val abrirSelector = {
        elegirFoto.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly))
    }

    Box(Modifier.fillMaxSize().background(EstuColores.FondoBuscar)) {
        // `h-80 hero-sky-bg opacity-70` detrás de las tarjetas.
        Box(Modifier.fillMaxWidth().height(320.dp).alpha(0.7f).fondoCielo())
        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState())) {
            Column(
                Modifier
                    .padding(start = 16.dp, end = 16.dp, top = 40.dp, bottom = 40.dp)
                    .widthIn(max = 768.dp)
                    .fillMaxWidth()
                    .align(Alignment.CenterHorizontally),
                verticalArrangement = Arrangement.spacedBy(20.dp),
            ) {
                estado.errores[CAMPO_GENERAL]?.let { CajaError(it) }
                Encabezado(estado, perfil, abrirSelector, viewModel::cambiarQuitarFoto)
                TusDatos(estado, perfil, opciones, viewModel::cambiarFormulario)
                Areas(estado, opciones, viewModel::alternar)
                Acciones(estado.guardando, onExplorar = { navegacion.buscar() }, onGuardar = viewModel::guardar)
                TarjetaEnlace(
                    icono = Icons.Outlined.FavoriteBorder,
                    fondoIcono = EstuColores.Rose50,
                    colorIcono = EstuColores.Rose500,
                    titulo = "Mis favoritos y solicitudes",
                    texto = "Carreras guardadas y pedidos de información, con tus permisos.",
                    onClick = navegacion::favoritos,
                )
                if (mostrarMisConsultas(perfil)) {
                    TarjetaEnlace(
                        icono = Icons.Outlined.ChatBubbleOutline,
                        fondoIcono = EstuColores.Brand50,
                        colorIcono = EstuColores.Brand600,
                        titulo = "Mis consultas",
                        insignia = perfil.consultasSinLeer.takeIf { it > 0 }?.let(::textoNuevas),
                        texto = "Tus conversaciones con los institutos a los que pediste información.",
                        onClick = navegacion::consultas,
                    )
                }
                Historial(
                    historial = estado.historial,
                    borrando = estado.borrando,
                    onTest = navegacion::test,
                    onVer = { navegacion.resultadoTest(it.id) },
                    onBorrar = viewModel::pedirBorrar,
                )
                Privacidad(
                    estado = estado,
                    perfil = perfil,
                    onDescargar = viewModel::descargar,
                    onCambioContrasena = viewModel::editarContrasena,
                    onGuardarContrasena = viewModel::guardarContrasena,
                )
                if (mostrarEliminarCuenta(perfil)) EliminarCuenta(estado, perfil, opciones, viewModel)
            }
            PiePagina()
        }
    }
}

// ---------------------------------------------------------------------
// Tarjetas
// ---------------------------------------------------------------------

private val FormaTarjeta = RoundedCornerShape(24.dp)

/** `bg-white rounded-3xl border border-white shadow-lg shadow-indigoSoft-600/5`. */
@Composable
private fun Seccion(
    modifier: Modifier = Modifier,
    relleno: Dp = 24.dp,
    borde: Color = Color.White,
    sombra: Color = EstuColores.Indigo600,
    alto: Dp = 10.dp,
    contenido: @Composable ColumnScope.() -> Unit,
) {
    Column(
        modifier
            .fillMaxWidth()
            .shadow(alto, FormaTarjeta, ambientColor = sombra.copy(alpha = 0.08f), spotColor = sombra.copy(alpha = 0.08f))
            .background(Color.White, FormaTarjeta)
            .border(1.dp, borde, FormaTarjeta)
            .clip(FormaTarjeta)
            .padding(relleno),
        content = contenido,
    )
}

@Composable
private fun TituloSeccion(texto: String, color: Color = EstuColores.Slate900) {
    Text(texto, style = estiloDisplay(18, FontWeight.Bold), color = color)
}

@Composable
private fun Subtitulo(texto: String, modifier: Modifier = Modifier) {
    Text(texto, style = estilo(12), color = EstuColores.Slate500, modifier = modifier)
}

@Composable
private fun Ayuda(texto: String, modifier: Modifier = Modifier) {
    Text(texto, style = estilo(11), color = EstuColores.Slate400, modifier = modifier.padding(top = 4.dp))
}

@Composable
private fun ErrorCampo(texto: String, modifier: Modifier = Modifier) {
    Text(texto, style = estilo(11, FontWeight.SemiBold), color = EstuColores.Rose600, modifier = modifier.padding(top = 4.dp))
}

/** `form.non_field_errors`: caja rose con el ícono de alerta. */
@Composable
private fun CajaError(texto: String) {
    Row(
        Modifier
            .fillMaxWidth()
            .background(EstuColores.Rose50, RoundedCornerShape(16.dp))
            .border(1.dp, EstuColores.Rose200, RoundedCornerShape(16.dp))
            .padding(12.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Icon(Icons.Outlined.ErrorOutline, null, tint = EstuColores.Rose700, modifier = Modifier.padding(top = 2.dp).size(16.dp))
        Text(texto, style = estilo(14, FontWeight.SemiBold), color = EstuColores.Rose700)
    }
}

// ---------------------------------------------------------------------
// Encabezado con foto
// ---------------------------------------------------------------------

@Composable
private fun Encabezado(
    estado: PerfilUiState,
    perfil: PerfilResumen,
    onElegirFoto: () -> Unit,
    onQuitarFoto: (Boolean) -> Unit,
) {
    Seccion(relleno = 0.dp, alto = 16.dp) {
        // Banda `h-24` y la foto montada encima (`-mt-12`).
        Box(Modifier.fillMaxWidth()) {
            Box(Modifier.fillMaxWidth().height(96.dp).background(DegradePrincipal))
            Box(Modifier.padding(start = 24.dp, top = 48.dp).size(96.dp)) {
                val vista = estado.fotoElegida?.vista
                if (vista != null) {
                    val imagen = remember(vista) { vista.asImageBitmap() }
                    Image(
                        imagen,
                        contentDescription = "Vista previa de tu nueva foto",
                        contentScale = ContentScale.Crop,
                        modifier = Modifier
                            .size(96.dp)
                            .shadow(1.dp, CircleShape)
                            .background(Color.White, CircleShape)
                            .padding(4.dp)
                            .clip(CircleShape),
                    )
                } else {
                    AvatarUsuario(
                        foto = if (perfil.tieneAvatar) estado.foto else null,
                        iniciales = perfil.iniciales,
                        tamanio = 96.dp,
                        tamanioTexto = 30.sp,
                        anillo = 4.dp,
                    )
                }
                Box(
                    Modifier
                        .align(Alignment.BottomEnd)
                        .offset(x = 4.dp, y = 4.dp)
                        .size(36.dp)
                        .shadow(4.dp, CircleShape)
                        .background(Color.White, CircleShape)
                        .border(1.dp, EstuColores.Slate200, CircleShape)
                        .clip(CircleShape)
                        .clickable(onClick = onElegirFoto)
                        .semantics { contentDescription = "Cambiar foto" },
                    contentAlignment = Alignment.Center,
                ) {
                    Icon(Icons.Outlined.PhotoCamera, null, tint = EstuColores.Slate700, modifier = Modifier.size(16.dp))
                }
            }
        }
        Column(Modifier.padding(start = 24.dp, end = 24.dp, top = 16.dp)) {
            Text(
                "¡Hola, ${perfil.nombreParaMostrar}!",
                style = estiloDisplay(24).copy(letterSpacing = (-0.4).sp),
                color = EstuColores.Slate900,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
            Text(
                buildAnnotatedString {
                    append(perfil.email)
                    if (perfil.esEquipo) {
                        append(" · ")
                        withStyle(SpanStyle(fontWeight = FontWeight.SemiBold, color = EstuColores.Indigo600)) {
                            append("Equipo EstuGuía")
                        }
                    }
                },
                style = estilo(14),
                color = EstuColores.Slate500,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
        }
        FlowRow(
            Modifier.padding(start = 24.dp, end = 24.dp, top = 24.dp, bottom = 24.dp),
            horizontalArrangement = Arrangement.spacedBy(12.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
            itemVerticalAlignment = Alignment.CenterVertically,
        ) {
            BotonContorno(
                texto = if (perfil.tieneAvatar) "Cambiar foto" else "Subir foto",
                icono = Icons.Outlined.FileUpload,
                onClick = onElegirFoto,
            )
            estado.fotoElegida?.let { Text(it.nombre, style = estilo(12), color = EstuColores.Slate500) }
            if (perfil.tieneAvatar) {
                Row(
                    Modifier
                        .clip(RoundedCornerShape(8.dp))
                        .toggleable(value = estado.quitarFoto, role = Role.Checkbox, onValueChange = onQuitarFoto),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Checkbox(
                        checked = estado.quitarFoto,
                        onCheckedChange = null,
                        colors = CheckboxDefaults.colors(checkedColor = EstuColores.Brand600, uncheckedColor = EstuColores.Slate300),
                        modifier = Modifier.size(32.dp),
                    )
                    Text("Quitar la foto actual", style = estilo(12, FontWeight.SemiBold), color = EstuColores.Slate500)
                }
            }
            Column(Modifier.fillMaxWidth()) {
                Text(
                    "JPG, PNG, WebP o GIF, hasta 5 MB. Se recorta cuadrada. Solo vos ves tu foto.",
                    style = estilo(11),
                    color = EstuColores.Slate400,
                )
                estado.errores[CAMPO_FOTO]?.let { ErrorCampo(it) }
            }
        }
    }
}

/** Botón píldora blanco con borde (`border-slate-200 bg-white`). */
@Composable
private fun BotonContorno(
    texto: String,
    icono: androidx.compose.ui.graphics.vector.ImageVector,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    habilitado: Boolean = true,
    cargando: Boolean = false,
) {
    Row(
        modifier
            .clip(CircleShape)
            .background(Color.White, CircleShape)
            .border(1.dp, EstuColores.Slate200, CircleShape)
            .clickable(enabled = habilitado && !cargando, onClick = onClick)
            .padding(horizontal = 16.dp, vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        if (cargando) {
            CircularProgressIndicator(Modifier.size(16.dp), color = EstuColores.Slate500, strokeWidth = 2.dp)
        } else {
            Icon(icono, null, tint = EstuColores.Slate600, modifier = Modifier.size(16.dp))
        }
        Text(texto, style = estilo(14, FontWeight.SemiBold), color = EstuColores.Slate700)
    }
}

/** Botón píldora indigo suave (`bg-indigoSoft-50 text-indigoSoft-600`). */
@Composable
private fun BotonSuave(
    texto: String,
    icono: androidx.compose.ui.graphics.vector.ImageVector,
    onClick: () -> Unit,
    cargando: Boolean = false,
    habilitado: Boolean = true,
) {
    Row(
        Modifier
            .clip(CircleShape)
            .background(EstuColores.Indigo50, CircleShape)
            .clickable(enabled = habilitado && !cargando, onClick = onClick)
            .padding(horizontal = 16.dp, vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        if (cargando) {
            CircularProgressIndicator(Modifier.size(16.dp), color = EstuColores.Indigo600, strokeWidth = 2.dp)
        } else {
            Icon(icono, null, tint = EstuColores.Indigo600, modifier = Modifier.size(16.dp))
        }
        Text(texto, style = estilo(14, FontWeight.SemiBold), color = EstuColores.Indigo600)
    }
}

// ---------------------------------------------------------------------
// Tus datos
// ---------------------------------------------------------------------

@Composable
private fun TusDatos(
    estado: PerfilUiState,
    perfil: PerfilResumen,
    opciones: OpcionesPerfil,
    onCambio: ((FormularioPerfil) -> FormularioPerfil) -> Unit,
) {
    val formulario = estado.formulario
    Seccion {
        TituloSeccion("Tus datos")
        Subtitulo("Tu nombre completo no se muestra en la comunidad: allí aparecés como «Nombre I.».")
        Spacer(Modifier.height(16.dp))
        Column(verticalArrangement = Arrangement.spacedBy(16.dp)) {
            CampoTexto(
                etiqueta = "Nombre y apellido",
                valor = formulario.nombre,
                onValor = { texto -> onCambio { it.copy(nombre = texto) } },
                placeholder = "Nombre y apellido",
                error = estado.errores[CAMPO_NOMBRE],
                opcionesTeclado = KeyboardOptions(capitalization = KeyboardCapitalization.Words),
            )
            Column {
                CampoTexto(
                    etiqueta = "Nombre visible",
                    valor = formulario.nombreVisible,
                    onValor = { texto -> onCambio { it.copy(nombreVisible = texto.take(40)) } },
                    placeholder = "Ej.: Luna",
                    error = estado.errores[CAMPO_NOMBRE_VISIBLE],
                    opcionesTeclado = KeyboardOptions(capitalization = KeyboardCapitalization.Words),
                )
                Ayuda("Cómo te saludamos en el sitio. Si lo dejás vacío, usamos tu primer nombre.")
            }
            Column {
                Text("EMAIL", style = EstiloEtiquetaCampo, color = EstuColores.Slate500)
                Spacer(Modifier.height(6.dp))
                Text(
                    perfil.email,
                    style = estilo(14),
                    color = EstuColores.Slate500,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier
                        .fillMaxWidth()
                        .background(EstuColores.Slate100, RoundedCornerShape(12.dp))
                        .border(1.dp, EstuColores.Slate200, RoundedCornerShape(12.dp))
                        .padding(horizontal = 16.dp, vertical = 12.dp),
                )
            }
            Selector(
                etiqueta = "Zona donde vivís o querés estudiar",
                opciones = listOf<Pair<Int?, String>>(null to "Seleccioná una zona...") +
                    opciones.localidades.map { it.id to textoLocalidad(it) },
                elegida = formulario.localidadId,
                error = estado.errores[CAMPO_LOCALIDAD],
                onElegir = { id -> onCambio { it.copy(localidadId = id) } },
            )
            Column {
                Selector(
                    etiqueta = "Rango de edad (opcional)",
                    opciones = listOf("" to "Prefiero no decirlo") + opciones.rangosEtarios.map { it.valor to it.etiqueta },
                    elegida = formulario.rangoEtario,
                    error = estado.errores[CAMPO_RANGO],
                    onElegir = { valor -> onCambio { it.copy(rangoEtario = valor) } },
                )
                Ayuda(
                    "Solo se usa en estadísticas agregadas y anónimas (nunca se muestra tu edad ni se " +
                        "comparte con nadie).",
                )
            }
        }
    }
}

// ---------------------------------------------------------------------
// Contraseña, dentro de «Privacidad y seguridad»
// (`parciales/tarjeta_contrasena.html`)
// ---------------------------------------------------------------------

/** Cambiar la contraseña o crear la primera (`POST perfil/contrasena/`). */
@Composable
private fun Contrasena(
    estado: PerfilUiState,
    perfil: PerfilResumen,
    onCambio: ((FormularioContrasena) -> FormularioContrasena) -> Unit,
    onGuardar: () -> Unit,
) {
    val formulario = estado.formularioContrasena
    val errores = estado.erroresContrasena
    Column {
        Text("Contraseña", style = estiloDisplay(14, FontWeight.Bold), color = EstuColores.Slate900)
        Subtitulo(subtituloSeguridad(perfil), Modifier.padding(top = 2.dp))
        estado.contrasenaGuardada?.let { mensaje ->
            Row(
                Modifier
                    .padding(top = 16.dp)
                    .fillMaxWidth()
                    .background(EstuColores.Emerald50, RoundedCornerShape(16.dp))
                    .border(1.dp, EstuColores.Emerald200, RoundedCornerShape(16.dp))
                    .padding(12.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Icon(
                    Icons.Outlined.CheckCircleOutline,
                    null,
                    tint = EstuColores.Emerald700,
                    modifier = Modifier.padding(top = 2.dp).size(16.dp),
                )
                Text(mensaje, style = estilo(14, FontWeight.SemiBold), color = EstuColores.Emerald700)
            }
        }
        Spacer(Modifier.height(16.dp))
        Column(verticalArrangement = Arrangement.spacedBy(16.dp)) {
            if (perfil.tieneContrasena) {
                CampoContrasena(
                    etiqueta = "Contraseña actual",
                    valor = formulario.actual,
                    onValor = { texto -> onCambio { it.copy(actual = texto) } },
                    error = errores[CAMPO_ACTUAL],
                    habilitado = !estado.guardandoContrasena,
                )
            }
            Column {
                CampoContrasena(
                    etiqueta = "Nueva contraseña",
                    valor = formulario.nueva,
                    onValor = { texto -> onCambio { it.copy(nueva = texto) } },
                    error = errores[CAMPO_NUEVA],
                    habilitado = !estado.guardandoContrasena,
                )
                Ayuda("Al menos 8 caracteres, no solo números.")
            }
            CampoContrasena(
                etiqueta = "Repetir nueva contraseña",
                valor = formulario.repetida,
                onValor = { texto -> onCambio { it.copy(repetida = texto) } },
                error = errores[CAMPO_REPETIDA],
                habilitado = !estado.guardandoContrasena,
            )
            errores[CAMPO_GENERAL]?.let { CajaError(it) }
            BotonContorno(
                texto = textoBotonContrasena(perfil.tieneContrasena),
                icono = Icons.Outlined.Key,
                onClick = onGuardar,
                cargando = estado.guardandoContrasena,
            )
        }
    }
}

/** `parciales/campo_contrasena.html`: con el ojito para ver lo escrito. */
@Composable
private fun CampoContrasena(
    etiqueta: String,
    valor: String,
    onValor: (String) -> Unit,
    error: String?,
    habilitado: Boolean,
) {
    var ver by rememberSaveable { mutableStateOf(false) }
    CampoTexto(
        etiqueta = etiqueta,
        valor = valor,
        onValor = onValor,
        error = error,
        habilitado = habilitado,
        transformacion = if (ver) VisualTransformation.None else PasswordVisualTransformation(),
        iconoFin = {
            IconButton(onClick = { ver = !ver }) {
                Icon(
                    if (ver) Icons.Outlined.VisibilityOff else Icons.Outlined.Visibility,
                    contentDescription = if (ver) "Ocultar contraseña" else "Mostrar contraseña",
                    tint = EstuColores.Slate400,
                )
            }
        },
        opcionesTeclado = KeyboardOptions(
            keyboardType = KeyboardType.Password,
            capitalization = KeyboardCapitalization.None,
            autoCorrectEnabled = false,
        ),
    )
}

/** `str(Localidad)`: «Palermo (Comuna 14, CABA)». */
fun textoLocalidad(localidad: Localidad) = "${localidad.nombre} (${localidad.partido}, ${localidad.provincia})"

/** El `<select>` de la web, con la etiqueta de `parciales/campo.html`. */
@Composable
private fun <T> Selector(
    etiqueta: String,
    opciones: List<Pair<T, String>>,
    elegida: T,
    error: String?,
    onElegir: (T) -> Unit,
) {
    var abierto by remember { mutableStateOf(false) }
    val texto = opciones.firstOrNull { it.first == elegida }?.second ?: opciones.first().second
    Column {
        Text(etiqueta.uppercase(), style = EstiloEtiquetaCampo, color = EstuColores.Slate500)
        Spacer(Modifier.height(6.dp))
        Box {
            OutlinedTextField(
                value = texto,
                onValueChange = {},
                readOnly = true,
                singleLine = true,
                isError = error != null,
                trailingIcon = { Icon(Icons.Outlined.ExpandMore, null) },
                textStyle = estilo(14),
                shape = RoundedCornerShape(12.dp),
                colors = coloresCampo(),
                modifier = Modifier.fillMaxWidth(),
            )
            // Capa tocable encima del campo (el campo de solo lectura no abre el menú).
            Box(
                Modifier
                    .matchParentSize()
                    .clip(RoundedCornerShape(12.dp))
                    .clickable(role = Role.DropdownList) { abierto = true }
                    .semantics { contentDescription = "$etiqueta: $texto" },
            )
            DropdownMenu(
                expanded = abierto,
                onDismissRequest = { abierto = false },
                containerColor = Color.White,
                modifier = Modifier.heightIn(max = 360.dp),
            ) {
                opciones.forEach { (valor, nombre) ->
                    val actual = valor == elegida
                    DropdownMenuItem(
                        text = {
                            Text(
                                nombre,
                                style = estilo(14, if (actual) FontWeight.SemiBold else FontWeight.Normal),
                                color = if (actual) EstuColores.Brand600 else EstuColores.Slate800,
                            )
                        },
                        onClick = {
                            abierto = false
                            onElegir(valor)
                        },
                    )
                }
            }
        }
        if (error != null) ErrorCampo(error)
    }
}

// ---------------------------------------------------------------------
// Áreas de interés
// ---------------------------------------------------------------------

@Composable
private fun Areas(estado: PerfilUiState, opciones: OpcionesPerfil, onAlternar: (Int) -> Unit) {
    Seccion {
        TituloSeccion("¿Qué te interesa estudiar?")
        Subtitulo("Elegí una o más áreas para recibir mejores recomendaciones.", Modifier.padding(bottom = 16.dp))
        if (opciones.areas.isEmpty()) {
            Text("Todavía no hay áreas de estudio cargadas.", style = estilo(12), color = EstuColores.Slate400)
        } else {
            // `grid grid-cols-2 gap-2`, con las filas de igual alto.
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                opciones.areas.chunked(2).forEach { fila ->
                    Row(Modifier.height(IntrinsicSize.Min), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        fila.forEach { area ->
                            OpcionArea(
                                nombre = area.nombre,
                                marcada = area.id in estado.formulario.areas,
                                onClick = { onAlternar(area.id) },
                                modifier = Modifier.weight(1f).fillMaxHeight(),
                            )
                        }
                        if (fila.size == 1) Spacer(Modifier.weight(1f))
                    }
                }
            }
        }
        estado.errores[CAMPO_AREAS]?.let { ErrorCampo(it) }
    }
}

@Composable
private fun OpcionArea(nombre: String, marcada: Boolean, onClick: () -> Unit, modifier: Modifier = Modifier) {
    val forma = RoundedCornerShape(16.dp)
    Box(
        modifier
            .clip(forma)
            .background(if (marcada) EstuColores.Indigo50 else Color.White, forma)
            .border(1.dp, if (marcada) EstuColores.Indigo200 else EstuColores.Slate200, forma)
            .toggleable(value = marcada, role = Role.Checkbox, onValueChange = { onClick() })
            .padding(horizontal = 12.dp, vertical = 10.dp),
        contentAlignment = Alignment.Center,
    ) {
        Text(
            nombre,
            style = estilo(12, FontWeight.SemiBold),
            color = if (marcada) EstuColores.Indigo600 else EstuColores.Slate600,
            textAlign = TextAlign.Center,
        )
    }
}

@Composable
private fun Acciones(guardando: Boolean, onExplorar: () -> Unit, onGuardar: () -> Unit) {
    // `flex-col-reverse` en el teléfono: primero el botón, después el enlace.
    Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(12.dp)) {
        BotonPrincipal(
            texto = "Guardar cambios",
            onClick = onGuardar,
            cargando = guardando,
            icono = Icons.Outlined.Save,
            modifier = Modifier.fillMaxWidth(),
        )
        Text(
            "Explorar carreras →",
            style = estilo(14, FontWeight.SemiBold),
            color = EstuColores.Slate500,
            modifier = Modifier.clip(RoundedCornerShape(8.dp)).clickable(onClick = onExplorar).padding(4.dp),
        )
    }
}

// ---------------------------------------------------------------------
// Mis favoritos / Mis consultas
// ---------------------------------------------------------------------

@Composable
private fun TarjetaEnlace(
    icono: androidx.compose.ui.graphics.vector.ImageVector,
    fondoIcono: Color,
    colorIcono: Color,
    titulo: String,
    texto: String,
    onClick: () -> Unit,
    insignia: String? = null,
) {
    Box(
        Modifier
            .fillMaxWidth()
            .shadow(10.dp, FormaTarjeta, ambientColor = EstuColores.Indigo600.copy(alpha = 0.08f), spotColor = EstuColores.Indigo600.copy(alpha = 0.08f))
            .background(Color.White, FormaTarjeta)
            .clip(FormaTarjeta)
            .clickable(onClick = onClick)
            .padding(20.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(16.dp)) {
            Row(Modifier.weight(1f), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                Box(Modifier.size(40.dp).background(fondoIcono, RoundedCornerShape(12.dp)), contentAlignment = Alignment.Center) {
                    Icon(icono, null, tint = colorIcono, modifier = Modifier.size(20.dp))
                }
                Column {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(titulo, style = estiloDisplay(16, FontWeight.Bold), color = EstuColores.Slate900)
                        if (insignia != null) {
                            Text(
                                insignia,
                                style = estilo(10, FontWeight.Bold),
                                color = Color.White,
                                modifier = Modifier
                                    .padding(start = 8.dp)
                                    .background(EstuColores.Rose500, CircleShape)
                                    .padding(horizontal = 8.dp, vertical = 2.dp),
                            )
                        }
                    }
                    Text(texto, style = estilo(12), color = EstuColores.Slate500)
                }
            }
            Icon(Icons.Outlined.ChevronRight, null, tint = EstuColores.Slate400, modifier = Modifier.size(20.dp))
        }
    }
}

// ---------------------------------------------------------------------
// Historial del test (RF07)
// ---------------------------------------------------------------------

@Composable
private fun Historial(
    historial: List<ResultadoHistorial>?,
    borrando: Int?,
    onTest: () -> Unit,
    onVer: (ResultadoHistorial) -> Unit,
    onBorrar: (ResultadoHistorial) -> Unit,
) {
    Seccion {
        FlowRow(
            Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalArrangement = Arrangement.spacedBy(12.dp),
            itemVerticalAlignment = Alignment.CenterVertically,
        ) {
            Column(Modifier.padding(end = 12.dp)) {
                TituloSeccion("Tus resultados del test vocacional")
                Subtitulo("Solo vos los ves. Podés borrar cualquiera, con sus respuestas y la devolución.")
            }
            BotonSuave("Hacer el test", Icons.Outlined.Explore, onTest)
        }
        when {
            historial == null -> Box(Modifier.fillMaxWidth().padding(top = 16.dp), contentAlignment = Alignment.Center) {
                CircularProgressIndicator(Modifier.size(24.dp), color = EstuColores.Brand600, strokeWidth = 2.dp)
            }
            historial.isEmpty() -> Text(
                "Todavía no hiciste el test con tu cuenta. Cuando lo hagas, vas a ver acá tus resultados.",
                style = estilo(14),
                color = EstuColores.Slate500,
                modifier = Modifier.padding(top = 16.dp),
            )
            else -> Column(Modifier.padding(top = 16.dp)) {
                historial.forEachIndexed { indice, resultado ->
                    if (indice > 0) Box(Modifier.fillMaxWidth().height(1.dp).background(EstuColores.Slate100))
                    FilaResultado(resultado, borrando == resultado.id, onVer, onBorrar)
                }
            }
        }
    }
}

@Composable
private fun FilaResultado(
    resultado: ResultadoHistorial,
    borrando: Boolean,
    onVer: (ResultadoHistorial) -> Unit,
    onBorrar: (ResultadoHistorial) -> Unit,
) {
    Row(
        Modifier.fillMaxWidth().padding(vertical = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Box(
            Modifier
                .widthIn(min = 56.dp)
                .heightIn(min = 40.dp)
                .background(
                    Brush.linearGradient(listOf(EstuColores.Brand600, EstuColores.Indigo600)),
                    RoundedCornerShape(12.dp),
                ),
            contentAlignment = Alignment.Center,
        ) {
            Text(resultado.codigo.ifBlank { "—" }, style = estiloDisplay(14), color = Color.White)
        }
        Column(Modifier.weight(1f)) {
            Text(fechaHoraDosDigitos(resultado.fecha), style = estilo(14, FontWeight.SemiBold), color = EstuColores.Slate800)
            Text(
                resultado.areasTexto.ifBlank { "Resultado del test" } + if (resultado.conIa) " · con IA" else "",
                style = estilo(11),
                color = EstuColores.Slate500,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
        }
        Text(
            "Ver",
            style = estilo(12, FontWeight.SemiBold),
            color = EstuColores.Slate600,
            modifier = Modifier
                .clip(CircleShape)
                .border(1.dp, EstuColores.Slate200, CircleShape)
                .clickable { onVer(resultado) }
                .padding(horizontal = 14.dp, vertical = 6.dp),
        )
        Box(
            Modifier
                .clip(CircleShape)
                .background(EstuColores.Rose50, CircleShape)
                .border(1.dp, EstuColores.Rose200, CircleShape)
                .clickable(enabled = !borrando) { onBorrar(resultado) }
                .padding(horizontal = 14.dp, vertical = 6.dp),
            contentAlignment = Alignment.Center,
        ) {
            Text(
                "Borrar",
                style = estilo(12, FontWeight.SemiBold),
                color = EstuColores.Rose700,
                modifier = Modifier.alpha(if (borrando) 0f else 1f),
            )
            if (borrando) CircularProgressIndicator(Modifier.size(14.dp), color = EstuColores.Rose700, strokeWidth = 2.dp)
        }
    }
}

// ---------------------------------------------------------------------
// Privacidad y seguridad (Ley 25.326, RF12)
// ---------------------------------------------------------------------

@Composable
private fun Privacidad(
    estado: PerfilUiState,
    perfil: PerfilResumen,
    onDescargar: (FormatoDatos, android.net.Uri?) -> Unit,
    onCambioContrasena: ((FormularioContrasena) -> FormularioContrasena) -> Unit,
    onGuardarContrasena: () -> Unit,
) {
    val descargando = estado.descargando
    var abierta by rememberSaveable { mutableStateOf(false) }
    var verPolitica by rememberSaveable { mutableStateOf(false) }
    if (verPolitica) ModalLegal(DocumentoLegal.Privacidad, onCerrar = { verPolitica = false })
    val alDescargar by rememberUpdatedState(onDescargar)
    val guardarJson = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument(FormatoDatos.Json.tipo)) {
        alDescargar(FormatoDatos.Json, it)
    }
    val guardarZip = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument(FormatoDatos.Csv.tipo)) {
        alDescargar(FormatoDatos.Csv, it)
    }

    Seccion(relleno = 20.dp) {
        Row(
            Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(12.dp))
                .clickable { abierta = !abierta },
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Box(Modifier.size(40.dp).background(EstuColores.Slate50, RoundedCornerShape(12.dp)), contentAlignment = Alignment.Center) {
                Icon(Icons.Outlined.VerifiedUser, null, tint = EstuColores.Slate500, modifier = Modifier.size(20.dp))
            }
            Text("Privacidad y seguridad", style = estiloDisplay(16, FontWeight.Bold), color = EstuColores.Slate900, modifier = Modifier.weight(1f))
            Icon(
                Icons.Outlined.ExpandMore,
                contentDescription = if (abierta) "Cerrar" else "Abrir",
                tint = EstuColores.Slate400,
                modifier = Modifier.size(20.dp).rotate(if (abierta) 180f else 0f),
            )
        }
        AnimatedVisibility(abierta) {
            Column(Modifier.padding(top = 16.dp)) {
                Text(
                    buildAnnotatedString {
                        append(
                            "Podés descargar todo lo que guardamos sobre vos: perfil, resultados del test, " +
                                "favoritos, solicitudes de información y actividad. Ley 25.326 de Protección " +
                                "de Datos Personales. ",
                        )
                        withStyle(SpanStyle(fontWeight = FontWeight.SemiBold, textDecoration = TextDecoration.Underline)) {
                            append("Política de privacidad")
                        }
                    },
                    style = estilo(12),
                    color = EstuColores.Slate500,
                    modifier = Modifier.clickable { verPolitica = true },
                )
                FlowRow(
                    Modifier.padding(top = 16.dp),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    BotonSuave(
                        "Descargar en JSON",
                        Icons.Outlined.Download,
                        onClick = {
                            guardarJson.launch(nombreArchivoMisDatos(FormatoDatos.Json))
                        },
                        cargando = descargando == FormatoDatos.Json,
                        habilitado = descargando == null,
                    )
                    BotonContorno(
                        "Descargar en CSV (.zip)",
                        Icons.Outlined.TableChart,
                        onClick = {
                            guardarZip.launch(nombreArchivoMisDatos(FormatoDatos.Csv))
                        },
                        cargando = descargando == FormatoDatos.Csv,
                        habilitado = descargando == null,
                    )
                }
                // Contraseña (`parciales/tarjeta_contrasena.html`), separada de las descargas.
                Box(Modifier.padding(vertical = 20.dp).fillMaxWidth().height(1.dp).background(EstuColores.Slate100))
                Contrasena(estado, perfil, onCambioContrasena, onGuardarContrasena)
            }
        }
    }
}

// ---------------------------------------------------------------------
// Eliminar mi cuenta (Ley 25.326, CU10)
// ---------------------------------------------------------------------

@Composable
private fun EliminarCuenta(estado: PerfilUiState, perfil: PerfilResumen, opciones: OpcionesPerfil, viewModel: PerfilViewModel) {
    Seccion(borde = EstuColores.Rose100, sombra = EstuColores.Rose600) {
        TituloSeccion("Eliminar mi cuenta", color = EstuColores.Rose700)
        Subtitulo("Borra tu cuenta y tus datos. No se puede deshacer.", Modifier.padding(top = 2.dp))
        Column(Modifier.padding(top = 16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            val parrafo = estilo(14)
            Text(
                "Si eliminás tu cuenta, vamos a borrar tu perfil, tu foto, tus resultados del test, tus " +
                    "favoritos, tus solicitudes de información y tus aportes en la comunidad.",
                style = parrafo,
                color = EstuColores.Slate700,
            )
            Text(
                "A los institutos que ya recibieron tus datos les vamos a pedir que dejen de usarlos. Las " +
                    "estadísticas de uso se conservan sin ningún dato que te identifique.",
                style = parrafo,
                color = EstuColores.Slate700,
            )
            Text("Te recomendamos descargar tus datos antes.", style = estilo(14, FontWeight.SemiBold), color = EstuColores.Slate700)
            CampoEliminar(
                etiqueta = buildAnnotatedString {
                    append("Escribí ")
                    withStyle(SpanStyle(fontWeight = FontWeight.Bold)) { append(opciones.fraseConfirmacion) }
                    append(" para confirmar")
                },
                valor = estado.confirmacion,
                onValor = viewModel::cambiarConfirmacion,
                contrasena = false,
            )
            if (perfil.tieneContrasena) {
                CampoEliminar(
                    etiqueta = buildAnnotatedString { append("Tu contraseña") },
                    valor = estado.contrasena,
                    onValor = viewModel::cambiarContrasena,
                    contrasena = true,
                )
            }
            estado.errorEliminar?.let { CajaError(it) }
            Row(
                Modifier
                    .clip(CircleShape)
                    .background(EstuColores.Rose600, CircleShape)
                    .clickable(enabled = !estado.eliminando, onClick = viewModel::pedirEliminar)
                    .padding(horizontal = 20.dp, vertical = 10.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                if (estado.eliminando) {
                    CircularProgressIndicator(Modifier.size(16.dp), color = Color.White, strokeWidth = 2.dp)
                } else {
                    Icon(Icons.Outlined.DeleteOutline, null, tint = Color.White, modifier = Modifier.size(16.dp))
                }
                Text("Eliminar mi cuenta", style = estilo(14, FontWeight.SemiBold), color = Color.White)
            }
        }
    }
}

@Composable
private fun CampoEliminar(
    etiqueta: androidx.compose.ui.text.AnnotatedString,
    valor: String,
    onValor: (String) -> Unit,
    contrasena: Boolean,
) {
    Column {
        Text(etiqueta, style = estilo(12, FontWeight.SemiBold), color = EstuColores.Slate600)
        Spacer(Modifier.height(4.dp))
        OutlinedTextField(
            value = valor,
            onValueChange = onValor,
            singleLine = true,
            textStyle = estilo(14),
            shape = RoundedCornerShape(12.dp),
            visualTransformation = if (contrasena) PasswordVisualTransformation() else androidx.compose.ui.text.input.VisualTransformation.None,
            keyboardOptions = KeyboardOptions(
                keyboardType = if (contrasena) KeyboardType.Password else KeyboardType.Text,
                capitalization = if (contrasena) KeyboardCapitalization.None else KeyboardCapitalization.Characters,
                autoCorrectEnabled = false,
            ),
            colors = OutlinedTextFieldDefaults.colors(
                focusedBorderColor = EstuColores.Rose400,
                unfocusedBorderColor = EstuColores.Slate200,
                focusedContainerColor = Color.White,
                unfocusedContainerColor = Color.White,
                cursorColor = EstuColores.Rose600,
            ),
            modifier = Modifier.widthIn(max = 288.dp).fillMaxWidth(),
        )
    }
}
