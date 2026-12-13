package ar.com.estuguia.data.model

/**
 * Estado del buscador, como el formulario de `web/buscar.html`: texto,
 * casillas marcadas por grupo, área elegida y orden. Los nombres de los
 * grupos son los parámetros de `GET catalogo/carreras/`.
 */
data class Busqueda(
    val texto: String = "",
    /** Grupo (`provincia`, `modalidad`, `duracion`, `turno`, `gestion`) → valores. */
    val seleccion: Map<String, Set<String>> = emptyMap(),
    val area: Int? = null,
    val orden: String = ORDEN_POR_DEFECTO,
) {
    /** Como `hay_filtros` de la web: alguna casilla o un área elegida. */
    val hayFiltros: Boolean
        get() = seleccion.values.any { it.isNotEmpty() } || area != null

    fun valores(grupo: String): List<String> = seleccion[grupo].orEmpty().sorted()

    fun estaMarcada(grupo: String, valor: String): Boolean =
        seleccion[grupo]?.contains(valor) == true

    fun alternar(grupo: String, valor: String): Busqueda {
        val actuales = seleccion[grupo].orEmpty()
        val nuevos = if (valor in actuales) actuales - valor else actuales + valor
        return copy(seleccion = (seleccion + (grupo to nuevos)).filterValues { it.isNotEmpty() })
    }

    companion object {
        const val ORDEN_POR_DEFECTO = "nombre"
        const val ZONA = "provincia"
        const val MODALIDAD = "modalidad"
        const val DURACION = "duracion"
        const val TURNO = "turno"
        const val GESTION = "gestion"
    }
}
