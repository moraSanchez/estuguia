package ar.com.estuguia.ui.navigation

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelStore
import androidx.lifecycle.ViewModelStoreOwner
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.LocalViewModelStoreOwner
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.NavDestination
import androidx.navigation.NavDestination.Companion.hasRoute
import androidx.navigation.NavHostController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import androidx.navigation.toRoute
import ar.com.estuguia.Contenedor
import ar.com.estuguia.data.repository.FinDeSesion
import ar.com.estuguia.ui.componentes.AvisoMensaje
import ar.com.estuguia.ui.componentes.LocalMensajero
import ar.com.estuguia.ui.componentes.Mensajero
import ar.com.estuguia.ui.componentes.TipoMensaje
import ar.com.estuguia.ui.componentes.textoSinLeer
import ar.com.estuguia.ui.screens.acceso.AvisoActivacion
import ar.com.estuguia.ui.screens.acceso.ESPERA_REENVIO_SEGUNDOS
import ar.com.estuguia.ui.screens.acceso.MENSAJE_CUENTA_GOOGLE_CREADA
import ar.com.estuguia.ui.screens.acceso.RecuperarContrasenaScreen
import ar.com.estuguia.ui.screens.acceso.RevisarCorreoScreen
import ar.com.estuguia.ui.screens.acceso.UnPasoMasScreen
import ar.com.estuguia.ui.screens.acceso.VALIDEZ_ENLACE_HORAS
import ar.com.estuguia.ui.screens.admin.AdminScreen
import ar.com.estuguia.ui.screens.admin.CatalogoScreen
import ar.com.estuguia.ui.screens.admin.ConveniosScreen
import ar.com.estuguia.ui.screens.admin.EditorCarreraScreen
import ar.com.estuguia.ui.screens.admin.EditorConvenioScreen
import ar.com.estuguia.ui.screens.admin.EditorInstitutoScreen
import ar.com.estuguia.ui.screens.admin.FILTRO_MODERACION_INICIAL
import ar.com.estuguia.ui.screens.admin.InstitutosScreen
import ar.com.estuguia.ui.screens.admin.LeadDetalleScreen
import ar.com.estuguia.ui.screens.admin.LeadsScreen
import ar.com.estuguia.ui.screens.admin.ModeracionScreen
import ar.com.estuguia.ui.screens.admin.MonitoreoScreen
import ar.com.estuguia.ui.screens.admin.NuevaCarreraScreen
import ar.com.estuguia.ui.screens.admin.SeccionPanel
import ar.com.estuguia.ui.screens.buscar.BuscarScreen
import ar.com.estuguia.ui.screens.comunidad.ComunidadScreen
import ar.com.estuguia.ui.screens.consultas.ConsultasScreen
import ar.com.estuguia.ui.screens.consultas.HiloScreen
import ar.com.estuguia.ui.screens.favoritos.FavoritosScreen
import ar.com.estuguia.ui.screens.fichas.Aviso
import ar.com.estuguia.ui.screens.fichas.FichaCarreraScreen
import ar.com.estuguia.ui.screens.fichas.FichaInstitutoScreen
import ar.com.estuguia.ui.screens.inicio.InicioScreen
import ar.com.estuguia.ui.screens.login.LoginScreen
import ar.com.estuguia.ui.screens.perfil.CUENTA_ELIMINADA
import ar.com.estuguia.ui.screens.perfil.PerfilScreen
import ar.com.estuguia.ui.screens.registro.RegistroScreen
import ar.com.estuguia.ui.screens.test.ResultadoTestScreen
import ar.com.estuguia.ui.screens.test.TestScreen
import kotlin.reflect.KClass
import kotlinx.coroutines.launch
import kotlinx.serialization.Serializable

/** Rutas tipadas de Navigation Compose, una por página de la web. */
@Serializable
object RutaLogin

@Serializable
object RutaRegistro

/** `registrarse/revisa-tu-correo/`: después de registrarse o pedir otro enlace. */
@Serializable
data class RutaRevisarCorreo(
    val email: String,
    val esperaSegundos: Int = ESPERA_REENVIO_SEGUNDOS,
    val validezHoras: Int = VALIDEZ_ENLACE_HORAS,
)

/** `cuenta/recuperar/`. */
@Serializable
object RutaRecuperarContrasena

/** `registrarse/google/`: cuenta nueva con Google, faltan las declaraciones. */
@Serializable
object RutaUnPasoMas

@Serializable
object RutaInicio

/** `buscar/?q=…&area=…&turno=…&modalidad=…`. */
@Serializable
data class RutaBuscar(
    val texto: String? = null,
    val area: Int? = null,
    val turno: String? = null,
    val modalidad: String? = null,
)

@Serializable
data class RutaFichaCarrera(val id: Int)

@Serializable
data class RutaFichaInstituto(val id: Int)

@Serializable
object RutaTest

/** `test-vocacional/resultados/<id>/`. */
@Serializable
data class RutaResultadoTest(val id: Int)

@Serializable
object RutaComunidad

@Serializable
object RutaFavoritos

/** «Mis consultas»; con [comunidad], abierta en la pestaña «Comunidad». */
@Serializable
data class RutaConsultas(val comunidad: Boolean = false)

@Serializable
data class RutaConsulta(val id: Int)

@Serializable
object RutaPerfil

/** `panel/`: portada del panel del equipo (pestaña Admin). */
@Serializable
object RutaAdmin

/** `panel/?estado=…&incompletas=1`. */
@Serializable
data class RutaCatalogo(val estado: String = "", val incompletas: Boolean = false)

/** `panel/carreras/<id>/`. */
@Serializable
data class RutaEditorCarrera(val id: Int)

/** El alta de una carrera, como en el Django Admin. */
@Serializable
object RutaNuevaCarrera

/** `panel/moderacion/?filtro=…`; con `respuestas`, baja a «Respuestas por revisar» (`#respuestas`). */
@Serializable
data class RutaModeracion(
    val filtro: String = FILTRO_MODERACION_INICIAL,
    val respuestas: Boolean = false,
)

/** `panel/monitoreo/`. */
@Serializable
object RutaMonitoreo

/** Las solicitudes de información del Django Admin. */
@Serializable
object RutaLeads

@Serializable
data class RutaLead(val id: Int)

/** Los institutos y convenios del Django Admin. */
@Serializable
object RutaInstitutos

/** Con id 0, uno nuevo. */
@Serializable
data class RutaEditorInstituto(val id: Int = 0)

@Serializable
object RutaConvenios

/** Con id 0, uno nuevo. */
@Serializable
data class RutaEditorConvenio(val id: Int = 0)

const val MENSAJE_SESION_VENCIDA = "Tu sesión venció. Volvé a iniciar sesión."

/** El mismo texto que `solo_equipo` de `web/views.py`. */
const val MENSAJE_SOLO_EQUIPO = "Esa sección es solo para el equipo de EstuGuía."

/** Aviso del login según cómo terminó la sesión. */
internal fun avisoDeFin(fin: FinDeSesion): Aviso = when (fin) {
    FinDeSesion.Cerrada -> Aviso("Cerraste sesión.", TipoMensaje.Exito)
    FinDeSesion.CuentaEliminada -> Aviso(CUENTA_ELIMINADA, TipoMensaje.Exito)
    FinDeSesion.Vencida -> Aviso(MENSAJE_SESION_VENCIDA, TipoMensaje.Aviso)
}

/**
 * Los ViewModels de cada árbol de navegación, separados de los de la
 * Activity para poder borrarlos al cerrar sesión. Sobrevive a los giros.
 */
internal class AlmacenNavegacion : ViewModel() {

    private class Duenio : ViewModelStoreOwner {
        override val viewModelStore = ViewModelStore()
    }

    private val duenios = mutableMapOf<Int, Duenio>()

    fun de(clave: Int): ViewModelStoreOwner = duenios.getOrPut(clave) { Duenio() }

    /** Borra los ViewModels de los demás árboles. */
    fun conservarSolo(clave: Int) {
        (duenios.keys - clave).forEach { duenios.remove(it)?.viewModelStore?.clear() }
    }

    override fun onCleared() = duenios.values.forEach { it.viewModelStore.clear() }
}

/** Clave del árbol de acceso; las sesiones se numeran desde 1. */
private const val SIN_SESION = 0

/**
 * Toda la app requiere sesión. Hay dos árboles de navegación separados:
 * - **Sin sesión** ([NavegacionAcceso]): login, registro y sus pasos.
 * - **Con sesión** ([NavegacionConSesion]): las páginas del sitio con la
 *   barra superior (`nav.html`) y la inferior (`menu_movil.html`).
 *
 * Al salir o vencer la sesión, el segundo se descarta entero: pila,
 * pestañas guardadas y ViewModels. Cada sesión empieza con uno nuevo.
 */
@Composable
fun EstuGuiaNavHost(contenedor: Contenedor) {
    val authRepository = contenedor.authRepository
    val sesionLeida by authRepository.haySesion.collectAsStateWithLifecycle(initialValue = null)

    val haySesion = sesionLeida
    if (haySesion == null) {
        // Leyendo DataStore: dura unos milisegundos.
        Box(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background))
        return
    }

    val almacen = viewModel<AlmacenNavegacion>()
    val scope = rememberCoroutineScope()
    val avisos = remember { SnackbarHostState() }
    val mensajero = remember(avisos, scope) { Mensajero(avisos, scope) }
    // Cambia con cada sesión: así tampoco se recupera la pila de una sesión
    // anterior que Android guardó al cerrar el proceso.
    var numeroSesion by rememberSaveable { mutableIntStateOf(SIN_SESION + 1) }
    var habiaSesion by rememberSaveable { mutableStateOf(false) }
    val clave = if (haySesion) numeroSesion else SIN_SESION

    LaunchedEffect(clave) {
        almacen.conservarSolo(clave)
        if (haySesion) {
            habiaSesion = true
        } else {
            contenedor.perfilRepository.olvidar()
            if (habiaSesion) {
                habiaSesion = false
                numeroSesion++
                val aviso = avisoDeFin(authRepository.consumirFinDeSesion())
                mensajero.mostrar(aviso.texto, aviso.tipo)
            }
        }
    }

    CompositionLocalProvider(LocalMensajero provides mensajero) {
        key(clave) {
            CompositionLocalProvider(LocalViewModelStoreOwner provides remember { almacen.de(clave) }) {
                if (haySesion) {
                    NavegacionConSesion(
                        contenedor = contenedor,
                        avisos = avisos,
                        mensajero = mensajero,
                        // En el scope de afuera: este árbol se descarta al salir.
                        onSalir = { scope.launch { authRepository.logout() } },
                    )
                } else {
                    NavegacionAcceso(avisos)
                }
            }
        }
    }
}

/** Login, registro y sus pasos: lo único que se ve sin sesión. */
@Composable
private fun NavegacionAcceso(avisos: SnackbarHostState) {
    val navController = rememberNavController()
    val irALogin: () -> Unit = { navController.irAAcceso(RutaLogin) }
    // Login y registro se reemplazan por «Revisá tu correo» (como el
    // redirect de la web); «Iniciá sesión» desde ahí vuelve a reemplazarla.
    val revisarCorreo: (AvisoActivacion) -> Unit = { aviso ->
        navController.irAAcceso(RutaRevisarCorreo(aviso.email, aviso.esperaSegundos, aviso.validezHoras))
    }
    val unPasoMas: () -> Unit = { navController.navigate(RutaUnPasoMas) { launchSingleTop = true } }
    // «← Volver a iniciar sesión» y «Cancelar»: al login que quedó debajo.
    val volverAlLogin: () -> Unit = { if (!navController.popBackStack()) irALogin() }

    Scaffold(
        snackbarHost = { SnackbarHost(avisos) { AvisoMensaje(it) } },
        // Estas pantallas manejan las barras del sistema.
        contentWindowInsets = WindowInsets(0),
        containerColor = MaterialTheme.colorScheme.background,
    ) { padding ->
        NavHost(
            navController = navController,
            startDestination = RutaLogin,
            modifier = Modifier.padding(padding).consumeWindowInsets(padding),
        ) {
            composable<RutaLogin> {
                LoginScreen(
                    onIrARegistro = { navController.irAAcceso(RutaRegistro) },
                    onRecuperarContrasena = { navController.navigate(RutaRecuperarContrasena) { launchSingleTop = true } },
                    onRevisarCorreo = revisarCorreo,
                    onUnPasoMas = unPasoMas,
                )
            }
            composable<RutaRegistro> {
                RegistroScreen(
                    onIrALogin = irALogin,
                    onRevisarCorreo = revisarCorreo,
                    onUnPasoMas = unPasoMas,
                )
            }
            composable<RutaRevisarCorreo> { entrada ->
                val ruta = entrada.toRoute<RutaRevisarCorreo>()
                RevisarCorreoScreen(
                    aviso = AvisoActivacion(ruta.email, ruta.esperaSegundos, ruta.validezHoras),
                    onIniciarSesion = irALogin,
                )
            }
            composable<RutaRecuperarContrasena> {
                RecuperarContrasenaScreen(onVolver = volverAlLogin)
            }
            composable<RutaUnPasoMas> {
                UnPasoMasScreen(onCancelar = volverAlLogin)
            }
        }
    }
}

@Composable
private fun NavegacionConSesion(
    contenedor: Contenedor,
    avisos: SnackbarHostState,
    mensajero: Mensajero,
    onSalir: () -> Unit,
) {
    val authRepository = contenedor.authRepository
    val perfilRepository = contenedor.perfilRepository
    val navController = rememberNavController()
    val scope = rememberCoroutineScope()

    val sesion by authRepository.sesion.collectAsStateWithLifecycle(initialValue = null)
    val perfil by perfilRepository.resumen.collectAsStateWithLifecycle()
    val fotoPerfil by perfilRepository.foto.collectAsStateWithLifecycle()
    val contactoEmail by contenedor.catalogoRepository.contactoEmail.collectAsStateWithLifecycle()
    val contactoActual = rememberUpdatedState(contactoEmail)
    // Manda el perfil; hasta que llega (o sin conexión), lo guardado al ingresar.
    val esEquipo = perfil?.esEquipo ?: sesion?.esEquipo ?: false

    val entrada by navController.currentBackStackEntryAsState()
    val destino = entrada?.destination
    // En el hilo, como la web en el celular: sin pestañas abajo.
    val enHilo = destino?.esRuta(RutaConsulta::class) == true

    val navegacion = remember(navController, mensajero) {
        object : Navegacion {
            override val contactoEmail: String get() = contactoActual.value

            override fun inicio() = navController.irAPestana(Pestana.Inicio)
            override fun buscar(texto: String?, area: Int?, turno: String?, modalidad: String?) {
                if (texto == null && area == null && turno == null && modalidad == null) {
                    navController.irAPestana(Pestana.Buscar)
                } else {
                    // Una búsqueda nueva reemplaza lo que había sobre el inicio.
                    navController.navigate(RutaBuscar(texto, area, turno, modalidad)) { popUpTo<RutaInicio>() }
                }
            }
            override fun fichaCarrera(id: Int) = navController.navigate(RutaFichaCarrera(id))
            override fun fichaInstituto(id: Int) = navController.navigate(RutaFichaInstituto(id))
            override fun test() = navController.irAPestana(Pestana.Test)
            override fun resultadoTest(id: Int) = navController.navigate(RutaResultadoTest(id)) {
                // Como el Post/Redirect/Get de la web: "atrás" vuelve al test, no a la carga.
                popUpTo<RutaTest>()
                launchSingleTop = true
            }
            override fun repetirTest() {
                if (!navController.popBackStack<RutaTest>(inclusive = false)) {
                    navController.navigate(RutaTest) { launchSingleTop = true }
                }
            }
            override fun comunidad() = navController.irAPestana(Pestana.Comunidad)
            override fun perfil() = navController.irASeccion(RutaPerfil)
            override fun favoritos() = navController.irASeccion(RutaFavoritos)
            override fun consultas() = navController.irASeccion(RutaConsultas())
            override fun notificacionesComunidad() = navController.irASeccion(RutaConsultas(comunidad = true))
            override fun consulta(id: Int) = navController.navigate(RutaConsulta(id)) { launchSingleTop = true }
            override fun volverAConsultas() {
                val anterior = navController.previousBackStackEntry?.destination
                if (anterior != null && anterior.esRuta(RutaConsultas::class)) {
                    navController.popBackStack()
                } else {
                    // Se abrió desde la ficha o Mis favoritos: el listado reemplaza al hilo.
                    navController.navigate(RutaConsultas()) {
                        navController.currentDestination?.id?.let { popUpTo(it) { inclusive = true } }
                        launchSingleTop = true
                    }
                }
            }
        }
    }

    // Datos de la barra superior: al entrar, en cada pantalla (como cada
    // carga de página en la web, así el contador de consultas sin leer
    // baja después de leer un hilo) y cada vez que vuelve a la app.
    LaunchedEffect(entrada?.id) { perfilRepository.actualizar() }
    LifecycleResumeEffect(Unit) {
        val trabajo = scope.launch { perfilRepository.actualizar() }
        onPauseOrDispose { trabajo.cancel() }
    }

    CompositionLocalProvider(LocalNavegacion provides navegacion) {
        Scaffold(
            topBar = {
                BarraSuperior(
                    perfil = perfil,
                    foto = fotoPerfil,
                    nombreGuardado = sesion?.nombre,
                    seccion = destino?.seccionCuenta(),
                    onLogo = navegacion::inicio,
                    onConsultas = navegacion::consultas,
                    onFavoritos = navegacion::favoritos,
                    onPerfil = navegacion::perfil,
                    onSalir = onSalir,
                )
            },
            bottomBar = {
                if (!enHilo) {
                    // Punto rojo de «Comunidad», como el de «Mis consultas»: sale del
                    // perfil, que se pide al entrar, en cada pantalla y al volver a la app.
                    val comunidadSinLeer = perfil?.comunidadSinLeer ?: 0
                    BarraInferior(
                        pestanas = pestanasVisibles(esEquipo),
                        elegida = destino?.pestana(),
                        onElegir = { navController.irAPestana(it) },
                        avisos = if (comunidadSinLeer > 0) {
                            mapOf(Pestana.Comunidad to textoSinLeer(comunidadSinLeer))
                        } else {
                            emptyMap()
                        },
                    )
                }
            },
            snackbarHost = { SnackbarHost(avisos) { AvisoMensaje(it) } },
            // Las barras de la app ya reservan su alto.
            contentWindowInsets = WindowInsets(0),
            containerColor = MaterialTheme.colorScheme.background,
        ) { padding ->
            NavHost(
                navController = navController,
                startDestination = RutaInicio,
                modifier = Modifier.padding(padding).consumeWindowInsets(padding),
            ) {
                composable<RutaInicio> { InicioScreen() }
                composable<RutaBuscar> { BuscarScreen() }
                composable<RutaFichaCarrera> { FichaCarreraScreen() }
                composable<RutaFichaInstituto> { FichaInstitutoScreen() }
                composable<RutaTest> { TestScreen() }
                composable<RutaResultadoTest> { ResultadoTestScreen() }
                composable<RutaComunidad> { ComunidadScreen() }
                composable<RutaFavoritos> { FavoritosScreen() }
                composable<RutaConsultas> { ConsultasScreen() }
                composable<RutaConsulta> { HiloScreen() }
                composable<RutaAdmin> {
                    AdminScreen(
                        onSeccion = navController::irASeccion,
                        onCatalogo = { filtros ->
                            navController.navigate(RutaCatalogo(filtros.estado, filtros.incompletas)) {
                                launchSingleTop = true
                            }
                        },
                        onModeracion = { filtro, respuestas ->
                            navController.navigate(RutaModeracion(filtro, respuestas)) { launchSingleTop = true }
                        },
                    )
                }
                composable<RutaCatalogo> {
                    CatalogoScreen(
                        onSeccion = navController::irASeccion,
                        onEditar = { id ->
                            navController.navigate(RutaEditorCarrera(id)) { launchSingleTop = true }
                        },
                        onNueva = { navController.navigate(RutaNuevaCarrera) { launchSingleTop = true } },
                    )
                }
                composable<RutaNuevaCarrera> {
                    NuevaCarreraScreen(
                        onSalir = { navController.salirDe<RutaNuevaCarrera>() },
                        onCarrera = { id ->
                            // «Atrás» desde el editor vuelve al catálogo, no al alta.
                            navController.navigate(RutaEditorCarrera(id)) {
                                popUpTo<RutaNuevaCarrera> { inclusive = true }
                            }
                        },
                    )
                }
                composable<RutaEditorCarrera> {
                    EditorCarreraScreen(
                        onSalir = { navController.salirDe<RutaEditorCarrera>() },
                        onFicha = navegacion::fichaCarrera,
                    )
                }
                composable<RutaModeracion> { entrada ->
                    ModeracionScreen(
                        onSeccion = navController::irASeccion,
                        irARespuestas = entrada.toRoute<RutaModeracion>().respuestas,
                    )
                }
                composable<RutaMonitoreo> {
                    MonitoreoScreen(
                        onSeccion = navController::irASeccion,
                        onInstituto = navegacion::fichaInstituto,
                    )
                }
                composable<RutaLeads> {
                    LeadsScreen(
                        onSeccion = navController::irASeccion,
                        onDetalle = { id -> navController.navigate(RutaLead(id)) { launchSingleTop = true } },
                    )
                }
                composable<RutaLead> {
                    LeadDetalleScreen(
                        onCarrera = { id ->
                            navController.navigate(RutaEditorCarrera(id)) { launchSingleTop = true }
                        },
                        onInstituto = navegacion::fichaInstituto,
                    )
                }
                composable<RutaInstitutos> {
                    InstitutosScreen(
                        onSeccion = navController::irASeccion,
                        onEditar = { id ->
                            navController.navigate(RutaEditorInstituto(id)) { launchSingleTop = true }
                        },
                        onAgregar = { navController.navigate(RutaEditorInstituto()) { launchSingleTop = true } },
                    )
                }
                composable<RutaEditorInstituto> {
                    EditorInstitutoScreen(
                        onSalir = { navController.salirDe<RutaEditorInstituto>() },
                        onFicha = navegacion::fichaInstituto,
                    )
                }
                composable<RutaConvenios> {
                    ConveniosScreen(
                        onSeccion = navController::irASeccion,
                        onEditar = { id ->
                            navController.navigate(RutaEditorConvenio(id)) { launchSingleTop = true }
                        },
                        onAgregar = { navController.navigate(RutaEditorConvenio()) { launchSingleTop = true } },
                    )
                }
                composable<RutaEditorConvenio> {
                    EditorConvenioScreen(
                        onSalir = { navController.salirDe<RutaEditorConvenio>() },
                        onInstituto = { id ->
                            navController.navigate(RutaEditorInstituto(id)) { launchSingleTop = true }
                        },
                    )
                }
                composable<RutaPerfil> { PerfilScreen() }
            }
        }
    }

    // Recuerda si es del equipo. Si le quitaron el acceso con el panel
    // abierto, sale al inicio con el aviso de la web.
    val equipoSegunPerfil = perfil?.esEquipo
    val enAdmin = destino?.pestana() == Pestana.Admin
    LaunchedEffect(equipoSegunPerfil, enAdmin) {
        if (equipoSegunPerfil == null) return@LaunchedEffect
        authRepository.actualizarEsEquipo(equipoSegunPerfil)
        if (!equipoSegunPerfil && enAdmin) {
            navController.irAlInicio()
            mensajero.mostrar(MENSAJE_SOLO_EQUIPO, TipoMensaje.Error)
        }
    }

    // Cuenta nueva con Google: como la web, al perfil, con el inicio debajo.
    LaunchedEffect(Unit) {
        if (authRepository.consumirCuentaRecienCreada()) {
            navController.irASeccion(RutaPerfil)
            mensajero.mostrar(MENSAJE_CUENTA_GOOGLE_CREADA)
        }
    }
}

private fun NavDestination.esRuta(ruta: KClass<*>): Boolean = hasRoute(ruta)

/** Pestaña marcada, como `PESTANAS` de `web/context_processors.py`. */
private fun NavDestination.pestana(): Pestana? = when {
    esRuta(RutaInicio::class) -> Pestana.Inicio
    esRuta(RutaBuscar::class) || esRuta(RutaFichaCarrera::class) ||
        esRuta(RutaFichaInstituto::class) -> Pestana.Buscar
    esRuta(RutaTest::class) || esRuta(RutaResultadoTest::class) -> Pestana.Test
    esRuta(RutaComunidad::class) -> Pestana.Comunidad
    esRuta(RutaAdmin::class) || esRuta(RutaCatalogo::class) || esRuta(RutaEditorCarrera::class) ||
        esRuta(RutaNuevaCarrera::class) ||
        esRuta(RutaModeracion::class) || esRuta(RutaMonitoreo::class) ||
        esRuta(RutaLeads::class) || esRuta(RutaLead::class) ||
        esRuta(RutaInstitutos::class) || esRuta(RutaEditorInstituto::class) ||
        esRuta(RutaConvenios::class) || esRuta(RutaEditorConvenio::class) -> Pestana.Admin
    else -> null
}

private fun NavDestination.seccionCuenta(): SeccionCuenta? = when {
    esRuta(RutaConsultas::class) || esRuta(RutaConsulta::class) -> SeccionCuenta.Consultas
    esRuta(RutaFavoritos::class) -> SeccionCuenta.Favoritos
    esRuta(RutaPerfil::class) -> SeccionCuenta.Perfil
    else -> null
}

/** Inicio como única pantalla de la pila. */
private fun NavHostController.irAlInicio() {
    navigate(RutaInicio) {
        popUpTo(graph.id) { inclusive = true }
        launchSingleTop = true
    }
}

/**
 * Login y registro se reemplazan entre sí, así "Atrás" no alterna entre
 * los dos: cierra la app.
 */
private fun NavHostController.irAAcceso(ruta: Any) {
    navigate(ruta) {
        popUpTo(graph.id) { inclusive = true }
        launchSingleTop = true
    }
}

/**
 * Navegación de barra inferior: guarda el estado de cada pestaña.
 *
 * El inicio nunca restaura: Navigation guarda lo que saca de la pila también
 * a nombre del destino de `popUpTo`, así que con `restoreState` volvería a
 * abrir la pantalla de la que se quiere salir.
 */
private fun NavHostController.irAPestana(pestana: Pestana) {
    val ruta: Any = when (pestana) {
        Pestana.Inicio -> RutaInicio
        Pestana.Buscar -> RutaBuscar()
        Pestana.Test -> RutaTest
        Pestana.Comunidad -> RutaComunidad
        Pestana.Admin -> RutaAdmin
    }
    cerrarSeccionesDeCuenta()
    navigate(ruta) {
        popUpTo<RutaInicio> { saveState = true }
        launchSingleTop = true
        restoreState = pestana != Pestana.Inicio
    }
}

/**
 * Saca Mis consultas, Mis favoritos y Perfil, con lo que se abrió encima.
 * No son de ninguna pestaña: si se guardaran con ella, al tocarla se
 * volverían a abrir.
 */
private fun NavHostController.cerrarSeccionesDeCuenta() {
    while (true) {
        val seccion = currentBackStack.value.lastOrNull { it.destination.seccionCuenta() != null } ?: return
        if (!popBackStack(seccion.destination.id, inclusive = true)) return
    }
}

/** El botón de volver de una pantalla; sin nada debajo, va al inicio. */
private inline fun <reified T : Any> NavHostController.salirDe() {
    if (previousBackStackEntry == null) irAlInicio() else popBackStack<T>(inclusive = true)
}

/** Mis consultas, Mis favoritos y Perfil: se abren sobre la pestaña actual. */
private fun NavHostController.irASeccion(ruta: Any) {
    navigate(ruta) { launchSingleTop = true }
}

/** Las pestañas del panel: «Atrás» vuelve siempre al resumen. */
private fun NavHostController.irASeccion(seccion: SeccionPanel) {
    val ruta: Any = when (seccion) {
        SeccionPanel.Resumen -> {
            popBackStack<RutaAdmin>(inclusive = false)
            return
        }
        SeccionPanel.Catalogo -> RutaCatalogo()
        SeccionPanel.Moderacion -> RutaModeracion()
        SeccionPanel.Monitoreo -> RutaMonitoreo
        SeccionPanel.Solicitudes -> RutaLeads
        SeccionPanel.Institutos -> RutaInstitutos
        SeccionPanel.Convenios -> RutaConvenios
    }
    navigate(ruta) {
        popUpTo<RutaAdmin>()
        launchSingleTop = true
    }
}
