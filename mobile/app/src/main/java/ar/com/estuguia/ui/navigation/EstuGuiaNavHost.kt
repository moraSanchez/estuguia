package ar.com.estuguia.ui.navigation

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.foundation.background
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.navigation.NavDestination.Companion.hasRoute
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import ar.com.estuguia.data.repository.AuthRepository
import ar.com.estuguia.ui.screens.carreras.CarrerasScreen
import ar.com.estuguia.ui.screens.login.LoginScreen
import kotlinx.serialization.Serializable

/** Rutas tipadas de Navigation Compose. */
@Serializable
object RutaLogin

@Serializable
object RutaCarreras

/**
 * La sesión guardada en DataStore decide la pantalla: con sesión se ve el
 * listado de carreras; sin sesión (o si expiró el refresh token), el login.
 */
@Composable
fun EstuGuiaNavHost(authRepository: AuthRepository) {
    val logueada by authRepository.estaLogueada
        .collectAsStateWithLifecycle(initialValue = null)

    val estado = logueada
    if (estado == null) {
        // Leyendo DataStore: dura unos milisegundos.
        Box(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background))
        return
    }

    val navController = rememberNavController()

    NavHost(
        navController = navController,
        startDestination = if (estado) RutaCarreras else RutaLogin,
    ) {
        composable<RutaLogin> { LoginScreen() }
        composable<RutaCarreras> { CarrerasScreen() }
    }

    LaunchedEffect(estado) {
        val destino: Any = if (estado) RutaCarreras else RutaLogin
        val actual = navController.currentDestination ?: return@LaunchedEffect
        if (!actual.hasRoute(destino::class)) {
            navController.navigate(destino) {
                popUpTo(navController.graph.id) { inclusive = true }
                launchSingleTop = true
            }
        }
    }
}
