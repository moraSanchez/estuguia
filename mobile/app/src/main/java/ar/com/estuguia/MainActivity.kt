package ar.com.estuguia

import android.os.Bundle
import android.graphics.Color
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import ar.com.estuguia.ui.navigation.EstuGuiaNavHost
import ar.com.estuguia.ui.theme.EstuGuiaTheme

class MainActivity : ComponentActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // La app es siempre clara (como la web): íconos oscuros en las barras.
        enableEdgeToEdge(
            statusBarStyle = SystemBarStyle.light(Color.TRANSPARENT, Color.TRANSPARENT),
            navigationBarStyle = SystemBarStyle.light(Color.TRANSPARENT, Color.TRANSPARENT),
        )
        val contenedor = (application as EstuGuiaApp).contenedor
        setContent {
            EstuGuiaTheme {
                EstuGuiaNavHost(authRepository = contenedor.authRepository)
            }
        }
    }
}
