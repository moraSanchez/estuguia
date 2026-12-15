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
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Modifier
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.navigation.NavDestination
import androidx.navigation.NavDestination.Companion.hasRoute
import androidx.navigation.NavGraph
import androidx.navigation.NavHostController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import androidx.navigation.toRoute
import ar.com.estuguia.Contenedor
import ar.com.estuguia.data.repository.Acceso
import ar.com.estuguia.ui.componentes.AvisoMensaje
import ar.com.estuguia.ui.componentes.LocalMensajero
import ar.com.estuguia.ui.componentes.Mensajero
import ar.com.estuguia.ui.screens.acceso.AvisoActivacion
import ar.com.estuguia.ui.screens.acceso.ESPERA_REENVIO_SEGUNDOS
import ar.com.estuguia.ui.screens.acceso.MENSAJE_CUENTA_GOOGLE_CREADA
import ar.com.estuguia.ui.screens.acceso.RecuperarContrasenaScreen
import ar.com.estuguia.ui.screens.acceso.RevisarCorreoScreen
import ar.com.estuguia.ui.screens.acceso.UnPasoMasScreen
import ar.com.estuguia.ui.screens.acceso.VALIDEZ_ENLACE_HORAS
import ar.com.estuguia.ui.screens.buscar.BuscarScreen
import ar.com.estuguia.ui.screens.comunidad.ComunidadScreen
import ar.com.estuguia.ui.screens.consultas.ConsultasScreen
import ar.com.estuguia.ui.screens.consultas.HiloScreen
import ar.com.estuguia.ui.screens.favoritos.FavoritosScreen
import ar.com.estuguia.ui.screens.fichas.FichaCarreraScreen
import ar.com.estuguia.ui.screens.fichas.FichaInstitutoScreen
import ar.com.estuguia.ui.screens.inicio.InicioScreen
import ar.com.estuguia.ui.screens.login.LoginScreen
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

/** `test-vocacional/resultados/<id>/`, o el último sin cuenta si `id` es null. */
@Serializable
data class RutaResultadoTest(val id: Int? = null)

@Serializable
object RutaComunidad

@Serializable
object RutaFavoritos

@Serializable
object RutaConsultas

@Serializable
data class RutaConsulta(val id: Int)

@Serializable
object RutaPerfil

/**
 * El [Acceso] guardado en DataStore decide la navegación:
 * - **SinElegir**: login o registro, sin barras.
 * - **Invitada** y **Logueada**: las páginas del sitio con la barra
 *   superior (`nav.html`) y la inferior (`menu_movil.html`). Si vence la
 *   sesión, vuelve al login; "Salir" deja explorando sin cuenta.
 */
@Composable
fun EstuGuiaNavHost(contenedor: Contenedor) {
    val authRepository = contenedor.authRepository
    val perfilRepository = contenedor.perfilRepository
    val accesoLeido by authRepository.acceso.collectAsStateWithLifecycle(initialValue = null)

    val acceso = accesoLeido
    if (acceso == null) {
        // Leyendo DataStore: dura unos milisegundos.
        Box(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background))
        return
    }

    val navController = rememberNavController()
    val scope = rememberCoroutineScope()
    val avisos = remember { SnackbarHostState() }
    val mensajero = remember(avisos, scope) { Mensajero(avisos, scope) }
    val accesoActual = rememberUpdatedState(acceso)
    // Solo cuenta el primer valor: cambiar el destino inicial después
    // reiniciaría la pila de navegación.
    val empiezaEnLogin = rememberSaveable { acceso == Acceso.SinElegir }

    val sesion by authRepository.sesion.collectAsStateWithLifecycle(initialValue = null)
    val perfil by perfilRepository.resumen.collectAsStateWithLifecycle()
    val fotoPerfil by perfilRepository.foto.collectAsStateWithLifecycle()
    val contactoEmail by contenedor.catalogoRepository.contactoEmail.collectAsStateWithLifecycle()
    val contactoActual = rememberUpdatedState(contactoEmail)

    val entrada by navController.currentBackStackEntryAsState()
    val destino = entrada?.destination
    val enAcceso = destino == null || destino.esAcceso()
    // En el hilo, como la web en el celular: sin pestañas abajo.
    val enHilo = destino?.esRuta(RutaConsulta::class) == true

    val navegacion = remember(navController, mensajero) {
        object : Navegacion {
            override val logueada: Boolean get() = accesoActual.value == Acceso.Logueada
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
            override fun resultadoTest(id: Int?) = navController.navigate(RutaResultadoTest(id)) {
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
            override fun consultas() = navController.irASeccion(RutaConsultas)
            override fun consulta(id: Int) = navController.navigate(RutaConsulta(id)) { launchSingleTop = true }
            override fun volverAConsultas() {
                val anterior = navController.previousBackStackEntry?.destination
                if (anterior != null && anterior.esRuta(RutaConsultas::class)) {
                    navController.popBackStack()
                } else {
                    // Se abrió desde la ficha o Mis favoritos: el listado reemplaza al hilo.
                    navController.navigate(RutaConsultas) {
                        navController.currentDestination?.id?.let { popUpTo(it) { inclusive = true } }
                        launchSingleTop = true
                    }
                }
            }
            override fun ingresar() = navController.irAAcceso(RutaLogin)
            override fun registrarse() = navController.irAAcceso(RutaRegistro)
            override fun pedirIngreso(mensaje: String) {
                mensajero.mostrar(mensaje)
                navController.irAAcceso(RutaLogin)
            }
        }
    }

    val explorarSinCuenta: () -> Unit = remember(navController, scope, authRepository) {
        {
            scope.launch {
                authRepository.entrarComoInvitada()
                // Si se abrió el login desde una página, vuelve a ella.
                if (!navController.volverDesdeAcceso()) navController.irAlInicio()
            }
        }
    }
    // Login y registro se reemplazan por «Revisá tu correo» (como el
    // redirect de la web); «Iniciá sesión» desde ahí vuelve a reemplazarla.
    val revisarCorreo: (AvisoActivacion) -> Unit = remember(navController) {
        { aviso -> navController.irAAcceso(RutaRevisarCorreo(aviso.email, aviso.esperaSegundos, aviso.validezHoras)) }
    }
    val unPasoMas: () -> Unit = remember(navController) {
        { navController.navigate(RutaUnPasoMas) { launchSingleTop = true } }
    }
    // «← Volver a iniciar sesión» y «Cancelar»: al login que quedó debajo.
    val volverAlLogin: () -> Unit = remember(navController) {
        { if (!navController.popBackStack()) navController.irAAcceso(RutaLogin) }
    }
    val salir: () -> Unit = remember(navController, scope, authRepository, perfilRepository, mensajero) {
        {
            scope.launch {
                authRepository.logout(quedarComoInvitada = true)
                perfilRepository.olvidar()
                navController.irAlInicio()
                mensajero.mostrar("Cerraste sesión.")
            }
        }
    }

    // Datos de la barra superior: al entrar, en cada pantalla (como cada
    // carga de página en la web, así el contador de consultas sin leer
    // baja después de leer un hilo) y cada vez que vuelve a la app.
    LaunchedEffect(acceso, entrada?.id) {
        if (acceso == Acceso.Logueada) perfilRepository.actualizar() else perfilRepository.olvidar()
    }
    LifecycleResumeEffect(acceso) {
        val trabajo = if (acceso == Acceso.Logueada) scope.launch { perfilRepository.actualizar() } else null
        onPauseOrDispose { trabajo?.cancel() }
    }

    CompositionLocalProvider(LocalNavegacion provides navegacion, LocalMensajero provides mensajero) {
        Scaffold(
            topBar = {
                if (!enAcceso) {
                    BarraSuperior(
                        logueada = acceso == Acceso.Logueada,
                        perfil = perfil,
                        foto = fotoPerfil,
                        nombreGuardado = sesion?.nombre,
                        seccion = destino?.seccionCuenta(),
                        onLogo = navegacion::inicio,
                        onIngresar = navegacion::ingresar,
                        onConsultas = navegacion::consultas,
                        onFavoritos = navegacion::favoritos,
                        onPerfil = navegacion::perfil,
                        onSalir = salir,
                    )
                }
            },
            bottomBar = {
                if (!enAcceso && !enHilo) {
                    BarraInferior(
                        elegida = destino?.pestana(),
                        onElegir = { navController.irAPestana(it) },
                    )
                }
            },
            snackbarHost = { SnackbarHost(avisos) { AvisoMensaje(it) } },
            // Login y registro manejan las barras del sistema; en el resto
            // las barras de la app ya reservan su alto.
            contentWindowInsets = WindowInsets(0),
            containerColor = MaterialTheme.colorScheme.background,
        ) { padding ->
            NavHost(
                navController = navController,
                startDestination = if (empiezaEnLogin) RutaLogin else RutaInicio,
                modifier = Modifier.padding(padding).consumeWindowInsets(padding),
            ) {
                composable<RutaLogin> {
                    LoginScreen(
                        onIrARegistro = navegacion::registrarse,
                        onExplorarSinCuenta = explorarSinCuenta,
                        onRecuperarContrasena = { navController.navigate(RutaRecuperarContrasena) { launchSingleTop = true } },
                        onRevisarCorreo = revisarCorreo,
                        onUnPasoMas = unPasoMas,
                    )
                }
                composable<RutaRegistro> {
                    RegistroScreen(
                        onIrALogin = navegacion::ingresar,
                        onExplorarSinCuenta = explorarSinCuenta,
                        onRevisarCorreo = revisarCorreo,
                        onUnPasoMas = unPasoMas,
                    )
                }
                composable<RutaRevisarCorreo> { entrada ->
                    val ruta = entrada.toRoute<RutaRevisarCorreo>()
                    RevisarCorreoScreen(
                        aviso = AvisoActivacion(ruta.email, ruta.esperaSegundos, ruta.validezHoras),
                        onIniciarSesion = navegacion::ingresar,
                    )
                }
                composable<RutaRecuperarContrasena> {
                    RecuperarContrasenaScreen(onVolver = volverAlLogin)
                }
                composable<RutaUnPasoMas> {
                    UnPasoMasScreen(onCancelar = volverAlLogin)
                }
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
                composable<RutaPerfil> {
                    PerfilScreen(onIniciarSesion = navegacion::ingresar, onCrearCuenta = navegacion::registrarse)
                }
            }
        }
    }

    // Reacciona a los cambios de acceso: login o registro exitoso, o
    // refresh token vencido.
    LaunchedEffect(acceso) {
        val actual = navController.currentDestination ?: return@LaunchedEffect
        if (acceso == Acceso.Logueada && actual.esAcceso()) {
            if (authRepository.consumirCuentaRecienCreada()) {
                // Cuenta nueva con Google: como la web, al perfil.
                navController.navigate(RutaPerfil) {
                    popUpTo(navController.graph.id) { inclusive = true }
                    launchSingleTop = true
                }
                mensajero.mostrar(MENSAJE_CUENTA_GOOGLE_CREADA)
                return@LaunchedEffect
            }
            // Como `?next=` de la web: vuelve a la página desde la que se
            // pidió ingresar (por ejemplo, la ficha); si no hay, al inicio.
            if (!navController.volverDesdeAcceso()) navController.irAlInicio()
        } else if (acceso == Acceso.SinElegir && !actual.esAcceso()) {
            navController.navigate(RutaLogin) {
                popUpTo(navController.graph.id) { inclusive = true }
                launchSingleTop = true
            }
        }
    }
}

private fun NavDestination.esRuta(ruta: KClass<*>): Boolean = hasRoute(ruta)

private fun NavDestination.esAcceso(): Boolean =
    esRuta(RutaLogin::class) || esRuta(RutaRegistro::class) || esRuta(RutaRevisarCorreo::class) ||
        esRuta(RutaRecuperarContrasena::class) || esRuta(RutaUnPasoMas::class)

/** Pestaña marcada, como `PESTANAS` de `web/context_processors.py`. */
private fun NavDestination.pestana(): Pestana? = when {
    esRuta(RutaInicio::class) -> Pestana.Inicio
    esRuta(RutaBuscar::class) || esRuta(RutaFichaCarrera::class) ||
        esRuta(RutaFichaInstituto::class) -> Pestana.Buscar
    esRuta(RutaTest::class) || esRuta(RutaResultadoTest::class) -> Pestana.Test
    esRuta(RutaComunidad::class) -> Pestana.Comunidad
    else -> null
}

private fun NavDestination.seccionCuenta(): SeccionCuenta? = when {
    esRuta(RutaConsultas::class) || esRuta(RutaConsulta::class) -> SeccionCuenta.Consultas
    esRuta(RutaFavoritos::class) -> SeccionCuenta.Favoritos
    esRuta(RutaPerfil::class) -> SeccionCuenta.Perfil
    else -> null
}

/** Inicio como única pantalla de la pila (después de entrar o salir). */
private fun NavHostController.irAlInicio() {
    navigate(RutaInicio) {
        popUpTo(graph.id) { inclusive = true }
        launchSingleTop = true
    }
}

/**
 * Saca login y registro de la pila si debajo hay otra página. Devuelve
 * `false` si no había adónde volver.
 */
private fun NavHostController.volverDesdeAcceso(): Boolean {
    val anterior = currentBackStack.value
        .map { it.destination }
        .lastOrNull { it !is NavGraph && !it.esAcceso() }
        ?: return false
    return popBackStack(anterior.id, inclusive = false)
}

/**
 * Login y registro se reemplazan entre sí, así "Atrás" no alterna entre
 * los dos; "Atrás" vuelve a la página desde la que se abrieron.
 */
private fun NavHostController.irAAcceso(ruta: Any) {
    val reemplazar = currentDestination?.takeIf { it.esAcceso() }?.id
    navigate(ruta) {
        if (reemplazar != null) popUpTo(reemplazar) { inclusive = true }
        launchSingleTop = true
    }
}

/** Navegación de barra inferior: guarda el estado de cada pestaña. */
private fun NavHostController.irAPestana(pestana: Pestana) {
    val ruta: Any = when (pestana) {
        Pestana.Inicio -> RutaInicio
        Pestana.Buscar -> RutaBuscar()
        Pestana.Test -> RutaTest
        Pestana.Comunidad -> RutaComunidad
    }
    navigate(ruta) {
        popUpTo<RutaInicio> { saveState = true }
        launchSingleTop = true
        restoreState = true
    }
}

/** Mis consultas, Mis favoritos y Perfil: se abren sobre la pestaña actual. */
private fun NavHostController.irASeccion(ruta: Any) {
    navigate(ruta) { launchSingleTop = true }
}
