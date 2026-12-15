package ar.com.estuguia.data.google

import android.content.Context
import androidx.credentials.CredentialManager
import androidx.credentials.CustomCredential
import androidx.credentials.GetCredentialRequest
import androidx.credentials.exceptions.GetCredentialCancellationException
import androidx.credentials.exceptions.GetCredentialException
import androidx.credentials.exceptions.NoCredentialException
import ar.com.estuguia.BuildConfig
import com.google.android.libraries.identity.googleid.GetSignInWithGoogleOption
import com.google.android.libraries.identity.googleid.GoogleIdTokenCredential
import com.google.android.libraries.identity.googleid.GoogleIdTokenParsingException

/** Lo que devuelve el selector de cuentas de Google. */
sealed interface CuentaGoogle {
    /** El ID token que verifica el backend (`POST auth/google/`) y el correo. */
    data class Elegida(val idToken: String, val email: String) : CuentaGoogle

    /** Cerró el selector sin elegir: como la web, solo se avisa. */
    data object Cancelada : CuentaGoogle

    data class Fallo(val mensaje: String) : CuentaGoogle
}

/**
 * «Continuar con Google» con Credential Manager: Android muestra el
 * selector de cuentas y devuelve un ID token emitido para el client ID web
 * (`BuildConfig.GOOGLE_CLIENT_ID`), el mismo que acepta el backend.
 */
object IngresoGoogle {

    /** Como la web sin `google_client_id`: sin client ID no hay botón. */
    val disponible: Boolean get() = BuildConfig.GOOGLE_CLIENT_ID.isNotBlank()

    const val MENSAJE_CANCELADO = "Cancelaste el ingreso con Google."
    private const val MENSAJE_FALLO = "No se pudo ingresar con Google. Probá de nuevo."

    /** [contexto] tiene que ser la Activity (el selector se muestra encima). */
    suspend fun elegirCuenta(contexto: Context): CuentaGoogle {
        val opcion = GetSignInWithGoogleOption.Builder(serverClientId = BuildConfig.GOOGLE_CLIENT_ID).build()
        val pedido = GetCredentialRequest.Builder().addCredentialOption(opcion).build()
        return try {
            val credencial = CredentialManager.create(contexto).getCredential(contexto, pedido).credential
            if (credencial is CustomCredential &&
                credencial.type == GoogleIdTokenCredential.TYPE_GOOGLE_ID_TOKEN_CREDENTIAL
            ) {
                val google = GoogleIdTokenCredential.createFrom(credencial.data)
                CuentaGoogle.Elegida(idToken = google.idToken, email = google.id)
            } else {
                CuentaGoogle.Fallo(MENSAJE_FALLO)
            }
        } catch (error: GetCredentialCancellationException) {
            CuentaGoogle.Cancelada
        } catch (error: NoCredentialException) {
            CuentaGoogle.Fallo("No encontramos una cuenta de Google en este teléfono. Agregala desde Ajustes y probá de nuevo.")
        } catch (error: GetCredentialException) {
            CuentaGoogle.Fallo(MENSAJE_FALLO)
        } catch (error: GoogleIdTokenParsingException) {
            CuentaGoogle.Fallo(MENSAJE_FALLO)
        }
    }
}
