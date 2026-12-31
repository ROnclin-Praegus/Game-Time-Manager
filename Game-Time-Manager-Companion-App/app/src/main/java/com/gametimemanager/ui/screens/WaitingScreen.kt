package com.gametimemanager.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.gametimemanager.data.Session
import com.gametimemanager.data.WindowsStatus
import com.gametimemanager.ui.Heading
import com.gametimemanager.ui.NeonButton
import com.gametimemanager.ui.NeonCard
import com.gametimemanager.ui.NeonDialog
import com.gametimemanager.ui.PageTitle
import com.gametimemanager.ui.theme.LocalNeon
import com.gametimemanager.ui.viewmodel.MainViewModel

@Composable
fun WaitingScreen(viewModel: MainViewModel) {
    val neon = LocalNeon.current
    val waiting by viewModel.waiting.collectAsState()
    val refused by viewModel.refused.collectAsState()
    var deleting by remember { mutableStateOf<List<Session>?>(null) }

    LazyColumn(
        Modifier.fillMaxSize(),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        item { PageTitle("Waiting sessions") }
        item { ConnectionCard(viewModel) }
        items(waiting, key = { it.id }) { session ->
            SessionCard(session, session.id in refused) { deleting = listOf(session) }
        }
        if (waiting.size > 1) item { NeonButton("Delete all", neon.red) { deleting = waiting } }
    }

    deleting?.let { gone ->
        NeonDialog("Delete", "Delete", neon.red, { viewModel.delete(gone) }, { deleting = null }) {
            Text(
                if (gone.size == 1) "Delete this session? Windows does not have it yet."
                else "Delete all ${gone.size} sessions? Windows does not have them yet.",
                color = neon.text
            )
        }
    }
}

/** Shows whether the Windows app can be reached, and how much waits for it. */
@Composable
fun ConnectionCard(viewModel: MainViewModel) {
    val neon = LocalNeon.current
    val waiting by viewModel.waiting.collectAsState()
    val status by viewModel.status.collectAsState()
    val busy by viewModel.busy.collectAsState()
    val settings by viewModel.settings.collectAsState()
    val (text, color) = when {
        settings?.complete == false -> "Not set up. See Settings." to neon.muted
        status == WindowsStatus.ACTIVE -> "Connected" to neon.green
        status == WindowsStatus.WRONG_KEY -> "Windows refused the key" to neon.red
        status == WindowsStatus.OFFLINE -> "Not active" to neon.muted
        else -> "Checking" to neon.muted
    }
    NeonCard {
        Heading("Windows app")
        Text("● $text", color = color, fontWeight = FontWeight.Bold)
        Text(
            when (waiting.size) {
                0 -> "No sessions are waiting."
                1 -> "1 session is waiting. It is sent when the Windows app is active."
                else -> "${waiting.size} sessions are waiting. They are sent when the Windows app is active."
            },
            color = neon.muted
        )
        if (waiting.isNotEmpty()) NeonButton("Send now", neon.cyan, enabled = !busy) { viewModel.sync(asked = true) }
    }
}

@Composable
private fun SessionCard(session: Session, refused: Boolean, onDelete: () -> Unit) {
    val neon = LocalNeon.current
    NeonCard {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Heading(session.gameName.ifEmpty { "Unnamed session" })
                if (session.tags.isNotEmpty()) Text(session.tags, color = neon.pink)
                for ((name, time) in listOf("Start" to session.startTime, "End  " to session.endTime)) {
                    Text("$name $time", color = neon.muted, fontFamily = FontFamily.Monospace, fontSize = 13.sp)
                }
                Text(
                    session.totalTime, color = neon.cyan, fontFamily = FontFamily.Monospace,
                    fontWeight = FontWeight.Bold, fontSize = 18.sp
                )
                if (refused) Text("Windows did not accept this session.", color = neon.red)
            }
            IconButton(onDelete) { Icon(Icons.Default.Delete, "Delete session", tint = neon.red) }
        }
    }
}
