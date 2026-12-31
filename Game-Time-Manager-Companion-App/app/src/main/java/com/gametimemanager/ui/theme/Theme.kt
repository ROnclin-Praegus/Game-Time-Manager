package com.gametimemanager.ui.theme

import android.app.Activity
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.SideEffect
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.platform.LocalView
import androidx.core.view.WindowCompat

@Composable
fun GameTimeTheme(dark: Boolean, content: @Composable () -> Unit) {
    val neon = if (dark) DarkNeon else LightNeon
    val scheme = (if (dark) darkColorScheme() else lightColorScheme()).copy(
        primary = neon.cyan, onPrimary = neon.bg, background = neon.bg, onBackground = neon.text,
        surface = neon.panel, onSurface = neon.text, onSurfaceVariant = neon.muted, outline = neon.line,
        error = neon.red
    )
    val view = LocalView.current
    SideEffect {
        val window = (view.context as Activity).window
        window.statusBarColor = neon.bg.toArgb()
        window.navigationBarColor = neon.side.toArgb()
        WindowCompat.getInsetsController(window, view).apply {
            isAppearanceLightStatusBars = !dark
            isAppearanceLightNavigationBars = !dark
        }
    }
    CompositionLocalProvider(LocalNeon provides neon) {
        MaterialTheme(colorScheme = scheme, content = content)
    }
}
