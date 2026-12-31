package com.gametimemanager.ui.screens

import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.runtime.withFrameMillis
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.graphics.Shadow
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.gametimemanager.data.OpenTimer
import com.gametimemanager.data.formatClock
import com.gametimemanager.data.formatStamp
import com.gametimemanager.data.splitTags
import com.gametimemanager.data.toggleTag
import com.gametimemanager.ui.DlcRows
import com.gametimemanager.ui.NeonButton
import com.gametimemanager.ui.NeonCard
import com.gametimemanager.ui.NeonChips
import com.gametimemanager.ui.NeonDialog
import com.gametimemanager.ui.NeonField
import com.gametimemanager.ui.PageTitle
import com.gametimemanager.ui.theme.LocalNeon
import com.gametimemanager.ui.viewmodel.MainViewModel

@Composable
fun TimerScreen(viewModel: MainViewModel) {
    val neon = LocalNeon.current
    val timer by viewModel.timer.collectAsState()
    val library by viewModel.library.collectAsState()
    val running = timer?.running == true
    var asking by rememberSaveable { mutableStateOf(false) }

    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        PageTitle("Timer")
        NeonCard {
            ClockPanel(timer)
            Column(
                Modifier.fillMaxWidth(),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                Text(
                    timer?.let { it.game.ifEmpty { "Unnamed session" } } ?: "Ready to play",
                    color = neon.cyan, fontSize = 22.sp, fontWeight = FontWeight.Bold, textAlign = TextAlign.Center
                )
                timer?.tags?.takeIf(String::isNotEmpty)?.let {
                    Text(it, color = neon.pink, textAlign = TextAlign.Center)
                }
                Text(
                    "Started: ${timer?.let { formatStamp(it.started) } ?: "--/--/---- --:--:--"}",
                    color = neon.muted, fontFamily = FontFamily.Monospace, fontSize = 13.sp
                )
            }
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                NeonButton(
                    if (timer != null && !running) "RESUME" else "START", neon.green, Modifier.weight(1f), !running
                ) { if (timer == null) asking = true else viewModel.resume() }
                NeonButton("PAUSE", neon.red, Modifier.weight(1f), running) { viewModel.pause() }
            }
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                NeonButton("SAVE", neon.cyan, Modifier.weight(1f), timer != null) { viewModel.save() }
                NeonButton("RESET", neon.muted, Modifier.weight(1f), timer != null) { viewModel.discard() }
            }
        }
        ConnectionCard(viewModel)
    }

    if (asking) {
        var game by rememberSaveable { mutableStateOf(viewModel.previous?.game.orEmpty()) }
        var tags by rememberSaveable { mutableStateOf(viewModel.previous?.tags.orEmpty()) }
        NeonDialog("New timer", "Start", neon.green, { viewModel.start(game, tags) }, { asking = false }) {
            val setGame = { name: String ->
                tags = library.withoutDlcTags(tags, game)
                game = name
            }
            NeonField("Game name (optional)", game, setGame)
            val games = library.suggestions(game)
            if (games.isNotEmpty()) NeonChips(games, emptyList(), setGame)

            val chosen = splitTags(tags)
            NeonField("Tags, separated by commas", tags, { tags = it }, "Base game - any%")
            val dlcTags = library.dlcTags(game)
            val otherTags = library.generalTags - dlcTags.toSet()
            if (otherTags.isNotEmpty()) NeonChips(otherTags, chosen) { tags = toggleTag(tags, it) }
            if (dlcTags.isNotEmpty()) DlcRows(dlcTags, chosen) { tags = toggleTag(tags, it) }
        }
    }
}

/** Big clock with an edge that glows and pulses while a session runs. */
@Composable
private fun ClockPanel(timer: OpenTimer?) {
    val neon = LocalNeon.current
    val running = timer?.running == true
    val color = if (running) neon.green else if (timer != null) neon.cyan else neon.muted
    var now by remember { mutableLongStateOf(System.currentTimeMillis()) }
    LaunchedEffect(timer) {
        while (running) withFrameMillis { now = System.currentTimeMillis() }
    }
    val pulse by rememberInfiniteTransition(label = "glow").animateFloat(
        0.4f, 1f, infiniteRepeatable(tween(1050), RepeatMode.Reverse), label = "glow"
    )

    BoxWithConstraints(
        Modifier.fillMaxWidth().padding(8.dp).drawBehind {
            val corner = CornerRadius(10.dp.toPx())
            val glow = if (running) pulse else if (timer != null) 0.35f else 0f
            drawRoundRect(neon.bg, cornerRadius = corner)
            for (width in 4..28 step 4) {
                drawRoundRect(color.copy(alpha = 0.09f * glow), cornerRadius = corner, style = Stroke(width.dp.toPx()))
            }
            drawRoundRect(if (timer != null) color else neon.line, cornerRadius = corner, style = Stroke(2.dp.toPx()))
        }
    ) {
        // The clock fills the panel, whatever font size the phone is set to
        val size = with(LocalDensity.current) { (maxWidth / 7.4f).toSp() }
        Column(
            Modifier.fillMaxWidth().padding(vertical = 22.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            Text(
                if (running) "● TRACKING" else if (timer != null) "● PAUSED" else "● STANDBY",
                color = color, fontSize = 15.sp, fontWeight = FontWeight.Bold, letterSpacing = 2.sp
            )
            Text(
                formatClock(timer?.elapsedAt(now) ?: 0),
                color = color,
                maxLines = 1,
                style = TextStyle(
                    fontFamily = FontFamily.Monospace, fontWeight = FontWeight.Bold, fontSize = size,
                    shadow = Shadow(color.copy(alpha = if (timer != null) 0.6f else 0f), blurRadius = 24f)
                )
            )
        }
    }
}
