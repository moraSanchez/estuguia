package ar.com.estuguia.ui.theme

import androidx.compose.ui.graphics.Color

/**
 * Paleta del sitio web (backend/tailwind.config.js y static/src/estuguia.css).
 * `brand` e `indigoSoft` son propios; el resto son las escalas de Tailwind
 * que usan las plantillas (slate para neutros, rose/amber/emerald para
 * estados).
 */
object EstuColores {
    // Marca (brand)
    val Brand50 = Color(0xFFEFF6FF)
    val Brand100 = Color(0xFFDBEAFE)
    val Brand200 = Color(0xFFBFDBFE)
    val Brand300 = Color(0xFF93C5FD) // solo en el fondo "cielo"
    val Brand400 = Color(0xFF60A5FA)
    val Brand500 = Color(0xFF3B82F6)
    val Brand600 = Color(0xFF2563EB)
    val Brand700 = Color(0xFF1D4ED8)
    val Brand900 = Color(0xFF1E3A8A)

    // Acento (indigoSoft)
    val Indigo50 = Color(0xFFEEF2FF)
    val Indigo100 = Color(0xFFE0E7FF)
    val Indigo200 = Color(0xFFC7D2FE)
    val Indigo500 = Color(0xFF6366F1)
    val Indigo600 = Color(0xFF4F46E5)

    // Neutros (slate)
    val Slate50 = Color(0xFFF8FAFC)
    val Slate100 = Color(0xFFF1F5F9)
    val Slate200 = Color(0xFFE2E8F0)
    val Slate300 = Color(0xFFCBD5E1)
    val Slate400 = Color(0xFF94A3B8)
    val Slate500 = Color(0xFF64748B)
    val Slate600 = Color(0xFF475569)
    val Slate700 = Color(0xFF334155)
    val Slate800 = Color(0xFF1E293B)
    val Slate900 = Color(0xFF0F172A)

    // Error y favoritos (rose)
    val Rose50 = Color(0xFFFFF1F2)
    val Rose200 = Color(0xFFFECDD3)
    val Rose500 = Color(0xFFF43F5E)
    val Rose600 = Color(0xFFE11D48)
    val Rose700 = Color(0xFFBE123C)

    // "Pendiente de actualización" y fechas de inscripción (amber)
    val Amber50 = Color(0xFFFFFBEB)
    val Amber200 = Color(0xFFFDE68A)
    val Amber700 = Color(0xFFB45309)
    val Amber800 = Color(0xFF92400E)
    val Amber900 = Color(0xFF78350F)

    // Convenio, inscripción abierta y verificado (emerald)
    val Emerald50 = Color(0xFFECFDF5)
    val Emerald200 = Color(0xFFA7F3D0)
    val Emerald600 = Color(0xFF059669)
    val Emerald700 = Color(0xFF047857)
    val Emerald800 = Color(0xFF065F46)

    /** Fondo del buscador: indigoSoft-50 al 70 % sobre blanco. */
    val FondoBuscar = Color(0xFFF3F6FF)
}
