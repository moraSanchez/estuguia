import java.util.Properties

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.kotlin.serialization)
}

// URL base de la API. Por defecto apunta al backend local a través de
// `adb reverse tcp:8000 tcp:8000`, que sirve igual en un celular por USB y
// en el emulador. Se puede cambiar sin tocar el código; gana la primera que
// esté definida:
//   1. Propiedad de Gradle: -Pestuguia.apiBaseUrl=http://10.0.2.2:8000/api/v1/
//   2. `local.properties` (no se commitea): estuguia.apiBaseUrl=http://...
//   3. El valor por defecto de acá abajo.
// Tiene que incluir `/api/v1/`: las rutas de EstuGuiaApi son relativas a eso.
val propiedadesLocales = Properties().apply {
    val archivo = rootProject.file("local.properties")
    if (archivo.exists()) archivo.inputStream().use { load(it) }
}
val apiBaseUrl: String = (
    providers.gradleProperty("estuguia.apiBaseUrl").orNull
        ?: propiedadesLocales.getProperty("estuguia.apiBaseUrl")
        ?: "http://127.0.0.1:8000/api/v1/"
    ).trim()
    .let { if (it.endsWith("/")) it else "$it/" } // Retrofit exige la barra final

// Client ID *web* de Google OAuth (el mismo `GOOGLE_OAUTH_CLIENT_ID` del
// backend), para «Continuar con Google» con Credential Manager. Como en la
// web, si no está definido el botón no aparece:
//   -Pestuguia.googleClientId=...  o  `local.properties`: estuguia.googleClientId=...
// En Google Cloud también hace falta un cliente de tipo Android con el
// paquete `ar.com.estuguia` y la huella SHA-1 de la clave que firma la app.
val googleClientId: String = (
    providers.gradleProperty("estuguia.googleClientId").orNull
        ?: propiedadesLocales.getProperty("estuguia.googleClientId")
        ?: ""
    ).trim()

android {
    namespace = "ar.com.estuguia"
    compileSdk {
        version = release(37)
    }

    defaultConfig {
        applicationId = "ar.com.estuguia"
        minSdk = 26
        targetSdk = 37
        versionCode = 1
        versionName = "1.0"

        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"

        buildConfigField("String", "API_BASE_URL", "\"$apiBaseUrl\"")
        buildConfigField("String", "GOOGLE_CLIENT_ID", "\"$googleClientId\"")
    }

    buildTypes {
        release {
            optimization {
                enable = true
                packageScope = setOf("androidx.**", "kotlin.**", "kotlinx.**")
            }
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    buildFeatures {
        compose = true
        buildConfig = true
    }
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.activity.compose)

    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.ui.graphics)
    implementation(libs.androidx.compose.ui.tooling.preview)
    implementation(libs.androidx.compose.material3)
    implementation(libs.androidx.compose.material.icons.extended)
    debugImplementation(libs.androidx.compose.ui.tooling)

    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.navigation.compose)
    implementation(libs.androidx.datastore.preferences)

    implementation(libs.retrofit)
    implementation(libs.retrofit.converter.kotlinx.serialization)
    implementation(libs.okhttp)
    implementation(libs.okhttp.logging.interceptor)
    implementation(libs.kotlinx.serialization.json)

    implementation(libs.androidx.credentials)
    implementation(libs.androidx.credentials.play.services.auth)
    implementation(libs.googleid)

    testImplementation(libs.junit)
    androidTestImplementation(libs.androidx.espresso.core)
    androidTestImplementation(libs.androidx.junit)
}
