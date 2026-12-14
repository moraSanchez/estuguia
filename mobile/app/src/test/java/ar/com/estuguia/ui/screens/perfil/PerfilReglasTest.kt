package ar.com.estuguia.ui.screens.perfil

import ar.com.estuguia.data.model.Localidad
import ar.com.estuguia.data.model.PerfilResumen
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import kotlinx.serialization.json.Json
import org.junit.Test
import java.time.LocalDate

class PerfilReglasTest {

    private fun perfil(rol: String = "estudiante", puedeEliminarse: Boolean = true) = PerfilResumen(
        id = 1,
        email = "luna@example.com",
        nombre = "Luna Pérez",
        rol = rol,
        nombreParaMostrar = "Luna",
        iniciales = "LP",
        puedeEliminarse = puedeEliminarse,
    )

    @Test
    fun nombreVacioNoSeGuarda() = assertEquals(
        mapOf(CAMPO_NOMBRE to NOMBRE_VACIO),
        validarFormulario(FormularioPerfil(nombre = "   ")),
    )

    @Test
    fun conNombreNoHayErrores() = assertTrue(validarFormulario(FormularioPerfil(nombre = "Luna")).isEmpty())

    @Test
    fun nombreVisibleSinEspaciosDeMas() = assertEquals("Luna Sol", normalizarNombreVisible("  Luna   Sol "))

    @Test
    fun nombreVisibleVacio() = assertEquals("", normalizarNombreVisible("   "))

    @Test
    fun cambiosRecortanElNombre() {
        val cambios = FormularioPerfil(nombre = " Luna Pérez ", nombreVisible = " Lu  na ", areas = listOf(3)).aCambios()
        assertEquals("Luna Pérez", cambios.nombre)
        assertEquals("Lu na", cambios.nombreVisible)
        assertEquals(listOf(3), cambios.areasInteres)
    }

    @Test
    fun formularioDesdeElPerfil() {
        val formulario = FormularioPerfil.de(
            perfil().copy(
                nombreVisible = "Lu",
                rangoEtario = "21-24",
                localidad = Localidad(7, "Palermo", "Comuna 14", "CABA"),
            ),
        )
        assertEquals(FormularioPerfil("Luna Pérez", "Lu", 7, "21-24", emptyList()), formulario)
    }

    @Test
    fun marcarYDesmarcarArea() {
        assertEquals(listOf(1, 2), alternarArea(listOf(1), 2, maximo = 10))
        assertEquals(listOf(1), alternarArea(listOf(1, 2), 2, maximo = 10))
    }

    @Test
    fun noSePasaDelTope() {
        val diez = (1..10).toList()
        assertNull(alternarArea(diez, 11, maximo = 10))
        // Desmarcar sí se puede.
        assertEquals((1..9).toList(), alternarArea(diez, 10, maximo = 10))
        assertEquals("Podés elegir hasta 10 áreas de interés.", mensajeTopeAreas(10))
    }

    @Test
    fun insigniaDeConsultasNuevas() {
        assertEquals("1 nueva", textoNuevas(1))
        assertEquals("3 nuevas", textoNuevas(3))
    }

    @Test
    fun nombreDelArchivoDeMisDatos() {
        val dia = LocalDate.of(2027, 3, 5)
        assertEquals("estuguia-mis-datos-20270305.json", nombreArchivoMisDatos(FormatoDatos.Json, dia))
        assertEquals("estuguia-mis-datos-20270305.zip", nombreArchivoMisDatos(FormatoDatos.Csv, dia))
    }

    @Test
    fun soloQuienPuedeVeEliminarCuenta() {
        assertTrue(mostrarEliminarCuenta(perfil()))
        assertFalse(mostrarEliminarCuenta(perfil(puedeEliminarse = false)))
    }

    @Test
    fun lectorInstitucionalNoVeMisConsultas() {
        assertTrue(mostrarMisConsultas(perfil()))
        assertFalse(mostrarMisConsultas(perfil(rol = PerfilResumen.ROL_LECTOR_INSTITUCIONAL)))
    }

    @Test
    fun zonaComoEnLaWeb() = assertEquals(
        "Palermo (Comuna 14, CABA)",
        textoLocalidad(Localidad(7, "Palermo", "Comuna 14", "CABA")),
    )

    @Test
    fun leeLosCamposNuevosDelPerfil() {
        val json = """
            {"id": 1, "email": "luna@example.com", "nombre": "Luna Pérez",
             "nombre_visible": "Lu", "rol": "estudiante", "localidad": null,
             "localidad_id": null, "rango_etario": "", "areas_interes": [],
             "areas_interes_ids": [], "tiene_google": true, "tiene_contrasena": false,
             "nombre_para_mostrar": "Lu", "iniciales": "L", "tiene_avatar": true,
             "avatar_version": 3, "consultas_sin_leer": 2, "es_equipo": false,
             "puede_eliminarse": true}
        """.trimIndent()
        val leido = Json { ignoreUnknownKeys = true }.decodeFromString(PerfilResumen.serializer(), json)
        assertEquals("Lu", leido.nombreVisible)
        assertEquals(3, leido.avatarVersion)
        assertFalse(leido.tieneContrasena)
        assertTrue(leido.puedeEliminarse)
    }
}
