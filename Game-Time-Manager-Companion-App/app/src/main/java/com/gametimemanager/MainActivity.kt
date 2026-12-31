package com.gametimemanager

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.viewModels
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.History
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.Timer
import androidx.compose.material3.Badge
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import com.gametimemanager.data.AppSettings
import com.gametimemanager.data.ThemeMode
import com.gametimemanager.ui.screens.SettingsScreen
import com.gametimemanager.ui.screens.TimerScreen
import com.gametimemanager.ui.screens.WaitingScreen
import com.gametimemanager.ui.theme.GameTimeTheme
import com.gametimemanager.ui.theme.LocalNeon
import com.gametimemanager.ui.viewmodel.MainViewModel
import com.gametimemanager.ui.viewmodel.MainViewModelFactory
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

enum class Page(val title: String, val icon: ImageVector) {
    TIMER("Timer", Icons.Default.Timer),
    WAITING("Waiting", Icons.Default.History),
    SETTINGS("Settings", Icons.Default.Settings)
}

class MainActivity : ComponentActivity() {

    private val viewModel: MainViewModel by viewModels {
        val app = application as GameTimeApplication
        MainViewModelFactory(app.sessionRepository, app.settingsRepository)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        lifecycleScope.launch {
            repeatOnLifecycle(Lifecycle.State.STARTED) {
                // shortcut: only while the app is on screen, use WorkManager when it must also send in the background
                while (true) {
                    viewModel.sync()
                    delay(15_000)
                }
            }
        }
        setContent {
            val settings by viewModel.settings.collectAsState()
            settings?.let {
                GameTimeTheme(it.theme == ThemeMode.DARK || it.theme == ThemeMode.SYSTEM && isSystemInDarkTheme()) {
                    MainAppScreen(viewModel, it)
                }
            }
        }
    }
}

@Composable
fun MainAppScreen(viewModel: MainViewModel, settings: AppSettings) {
    val neon = LocalNeon.current
    var page by rememberSaveable { mutableStateOf(Page.TIMER) }
    val waiting by viewModel.waiting.collectAsState()
    val notice by viewModel.notice.collectAsState()
    var noticeColor by remember { mutableStateOf(neon.green) }
    val snackbar = remember { SnackbarHostState() }

    LaunchedEffect(notice) {
        notice?.let {
            noticeColor = if (it.isError) neon.red else neon.green
            snackbar.showSnackbar(it.text)
            viewModel.clearNotice()
        }
    }

    Scaffold(
        containerColor = neon.bg,
        topBar = {
            Text(
                buildAnnotatedString {
                    append("GAME ")
                    withStyle(SpanStyle(neon.cyan)) { append("TIME") }
                    append(" MANAGER")
                },
                color = neon.text, fontSize = 20.sp, fontWeight = FontWeight.Bold,
                modifier = Modifier.fillMaxWidth().background(neon.side).padding(horizontal = 16.dp, vertical = 14.dp)
            )
        },
        snackbarHost = {
            SnackbarHost(snackbar) {
                val shape = RoundedCornerShape(6.dp)
                Text(
                    it.visuals.message, color = neon.text, fontWeight = FontWeight.Bold,
                    modifier = Modifier.fillMaxWidth().padding(16.dp).background(neon.panel, shape)
                        .border(2.dp, noticeColor, shape).padding(horizontal = 18.dp, vertical = 12.dp)
                )
            }
        },
        bottomBar = {
            NavigationBar(containerColor = neon.side) {
                Page.entries.forEach { item ->
                    NavigationBarItem(
                        selected = page == item,
                        onClick = { page = item },
                        label = { Text(item.title) },
                        icon = {
                            BadgedBox(badge = {
                                if (item == Page.WAITING && waiting.isNotEmpty()) {
                                    Badge(containerColor = neon.pink, contentColor = neon.bg) { Text("${waiting.size}") }
                                }
                            }) { Icon(item.icon, contentDescription = null) }
                        },
                        colors = NavigationBarItemDefaults.colors(
                            selectedIconColor = neon.cyan, selectedTextColor = neon.cyan,
                            indicatorColor = neon.pressed(neon.cyan),
                            unselectedIconColor = neon.muted, unselectedTextColor = neon.muted
                        )
                    )
                }
            }
        }
    ) { innerPadding ->
        Box(Modifier.fillMaxSize().padding(innerPadding)) {
            when (page) {
                Page.TIMER -> TimerScreen(viewModel)
                Page.WAITING -> WaitingScreen(viewModel)
                Page.SETTINGS -> SettingsScreen(viewModel, settings)
            }
        }
    }
}
