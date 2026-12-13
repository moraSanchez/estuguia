package ar.com.estuguia.ui.navigation

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Modifier
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.navigation.NavDestination
import androidx.navigation.NavDestination.Companion.hasRoute
import androidx.navigation.NavHostController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import ar.com.estuguia.data.repository.Acceso
import ar.com.estuguia.data.repository.AuthRepository
import ar.com.estuguia.ui.screens.carreras.CarrerasScreen
import ar.com.estuguia.ui.screens.favoritos.FavoritosScreen
import ar.com.estuguia.ui.screens.login.LoginScreen
import ar.com.estuguia.ui.screens.perfil.PerfilScreen
import ar.com.estuguia.ui.screens.registro.RegistroScreen
import ar.com.estuguia.ui.screens.test.TestScreen
import kotlinx.coroutines.launch
import kotlinx.serialization.Serializable

/** Rutas tipadas de Navigation Compose. */
@Serializable
object RutaLogin

@Serializable
object RutaRegistro

@Serializable
object RutaBuscar

@Serializable
object RutaTest

@Serializable
object RutaFavoritos

@Serializable
object RutaPerfil

/**
 * El [Acceso] guardado en DataStore decide la navegación:
 * - **SinElegir**: login o registro, sin barra inferior.
 * - **Invitada**: catálogo y barra inferior; las pestañas que piden cuenta
 *   invitan a iniciar sesión o registrarse (sin cerrar el modo invitado).
 * - **Logueada**: catálogo y barra inferior. Si se cierra la sesión o vence
 *   el refresh token, vuelve al login.
 */
@Composable
fun EstuGuiaNavHost(authRepository: AuthRepository) {
    val accesoLeido by authRepository.acceso.collectAsStateWithLifecycle(initialValue = null)

    val acceso = accesoLeido
    if (acceso == null) {
        // Leyendo DataStore: dura unos milisegundos.
        Box(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background))
        return
    }

    val navController = rememberNavController()
    val scope = rememberCoroutineScope()
    // Las pantallas leen el acceso desde un State estable, para que el
    // grafo de navegación no se rearme cada vez que cambia.
    val accesoActual = rememberUpdatedState(acceso)
    // Solo cuenta el primer valor: cambiar el destino inicial después
    // reiniciaría la pila de navegación.
    val empiezaEnLogin = rememberSaveable { acceso == Acceso.SinElegir }

    val entrada by navController.currentBackStackEntryAsState()
    val pestanaActual = Pestana.entries.firstOrNull { entrada?.destination?.esRuta(it.ruta) == true }

    // Recordados para que el grafo del NavHost no cambie entre recomposiciones.
    val irALogin: () -> Unit = remember(navController) { { navController.irAAcceso(RutaLogin) } }
    val irARegistro: () -> Unit = remember(navController) { { navController.irAAcceso(RutaRegistro) } }
    val explorarSinCuenta: () -> Unit = remember(navController, scope, authRepository) {
        {
            scope.launch {
                authRepository.entrarComoInvitada()
                navController.irAlInicio()
            }
        }
    }

    Scaffold(
        bottomBar = {
            if (pestanaActual != null) {
                BarraInferior(
                    elegida = pestanaActual,
                    onElegir = { navController.irAPestana(it) },
                )
            }
        },
        // Cada pantalla maneja las barras del sistema; acá solo se reserva
        // el alto de la barra inferior.
        contentWindowInsets = WindowInsets(0),
        containerColor = MaterialTheme.colorScheme.background,
    ) { padding ->
        NavHost(
            navController = navController,
            startDestination = if (empiezaEnLogin) RutaLogin else RutaBuscar,
            modifier = Modifier.padding(padding).consumeWindowInsets(padding),
        ) {
            composable<RutaLogin> {
                LoginScreen(onIrARegistro = irARegistro, onExplorarSinCuenta = explorarSinCuenta)
            }
            composable<RutaRegistro> {
                RegistroScreen(onIrALogin = irALogin, onExplorarSinCuenta = explorarSinCuenta)
            }
            composable<RutaBuscar> { CarrerasScreen() }
            composable<RutaTest> {
                TestScreen(
                    invitada = accesoActual.value == Acceso.Invitada,
                    onIniciarSesion = irALogin,
                    onCrearCuenta = irARegistro,
                )
            }
            composable<RutaFavoritos> {
                FavoritosScreen(
                    invitada = accesoActual.value == Acceso.Invitada,
                    onIniciarSesion = irALogin,
                    onCrearCuenta = irARegistro,
                )
            }
            composable<RutaPerfil> {
                PerfilScreen(onIniciarSesion = irALogin, onCrearCuenta = irARegistro)
            }
        }
    }

    // Reacciona a los cambios de acceso: login o registro exitoso, cierre de
    // sesión o refresh token vencido.
    LaunchedEffect(acceso) {
        val actual = navController.currentDestination ?: return@LaunchedEffect
        val enAcceso = actual.esRuta(RutaLogin) || actual.esRuta(RutaRegistro)
        // La invitada puede abrir el login desde una pestaña y volver, así
        // que en ese caso no se fuerza ningún destino.
        if (acceso == Acceso.Logueada && enAcceso) {
            navController.irAlInicio()
        } else if (acceso == Acceso.SinElegir && !enAcceso) {
            navController.navigate(RutaLogin) {
                popUpTo(navController.graph.id) { inclusive = true }
                launchSingleTop = true
            }
        }
    }
}

private fun NavDestination.esRuta(ruta: Any): Boolean = hasRoute(ruta::class)

/** Buscar como única pantalla de la pila (después de entrar). */
private fun NavHostController.irAlInicio() {
    navigate(RutaBuscar) {
        popUpTo(graph.id) { inclusive = true }
        launchSingleTop = true
    }
}

/**
 * Login y registro funcionan como pestañas: se reemplazan entre sí, así
 * "Atrás" no alterna entre las dos. Si se llegó desde una pestaña de la
 * barra (modo invitado), "Atrás" vuelve a esa pestaña.
 */
private fun NavHostController.irAAcceso(ruta: Any) {
    val reemplazar = currentDestination
        ?.takeIf { it.esRuta(RutaLogin) || it.esRuta(RutaRegistro) }
        ?.id
    navigate(ruta) {
        if (reemplazar != null) popUpTo(reemplazar) { inclusive = true }
        launchSingleTop = true
    }
}

/** Navegación estándar de barra inferior: guarda el estado de cada pestaña. */
private fun NavHostController.irAPestana(pestana: Pestana) {
    navigate(pestana.ruta) {
        popUpTo<RutaBuscar> { saveState = true }
        launchSingleTop = true
        restoreState = true
    }
}
