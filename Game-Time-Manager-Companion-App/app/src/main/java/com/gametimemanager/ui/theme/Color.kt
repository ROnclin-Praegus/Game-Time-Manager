package com.gametimemanager.ui.theme

import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.compositeOver

/** The colors of the Windows app; same names and values as in its theme.py. */
data class Neon(
    val bg: Color, val side: Color, val panel: Color, val field: Color, val line: Color, val text: Color,
    val muted: Color, val cyan: Color, val pink: Color, val green: Color, val red: Color
) {
    fun fill(color: Color) = color.copy(alpha = 0.12f).compositeOver(panel)
    fun pressed(color: Color) = color.copy(alpha = 0.30f).compositeOver(panel)
}

val DarkNeon = Neon(
    bg = Color(0xFF090A14), side = Color(0xFF0D0F20), panel = Color(0xFF11132A), field = Color(0xFF1A1D3A),
    line = Color(0xFF2E3366), text = Color(0xFFE8EAFF), muted = Color(0xFF8A90C0), cyan = Color(0xFF00E5FF),
    pink = Color(0xFFFF2E97), green = Color(0xFF2BFF88), red = Color(0xFFFF4D5E)
)
val LightNeon = Neon(
    bg = Color(0xFFE8EAF6), side = Color(0xFFF6F7FD), panel = Color(0xFFFFFFFF), field = Color(0xFFEFF1FA),
    line = Color(0xFFB9BEE0), text = Color(0xFF15172E), muted = Color(0xFF5D6288), cyan = Color(0xFF006A86),
    pink = Color(0xFFB3136B), green = Color(0xFF0B7A3B), red = Color(0xFFC01F35)
)

val LocalNeon = staticCompositionLocalOf { DarkNeon }
