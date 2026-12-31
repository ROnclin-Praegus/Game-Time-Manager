package com.gametimemanager.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.gametimemanager.data.AppSettings
import com.gametimemanager.data.ThemeMode
import com.gametimemanager.ui.Heading
import com.gametimemanager.ui.NeonButton
import com.gametimemanager.ui.NeonCard
import com.gametimemanager.ui.NeonField
import com.gametimemanager.ui.PageTitle
import com.gametimemanager.ui.theme.LocalNeon
import com.gametimemanager.ui.viewmodel.MainViewModel

@Composable
fun SettingsScreen(viewModel: MainViewModel, settings: AppSettings) {
    val neon = LocalNeon.current
    val busy by viewModel.busy.collectAsState()
    var address by rememberSaveable(settings.address) { mutableStateOf(settings.address) }
    var key by rememberSaveable(settings.key) { mutableStateOf(settings.key) }

    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        PageTitle("Settings")
        NeonCard {
            Heading("Windows app")
            Text(
                "In the Windows app, open Settings and switch on \"Receive sessions from the phone app\". Copy the " +
                    "address and the key from there. Both devices must be on the same home network.",
                color = neon.muted
            )
            NeonField(
                "Address", address, { address = it }, "http://192.168.1.20:8080",
                KeyboardOptions(autoCorrect = false, keyboardType = KeyboardType.Uri)
            )
            NeonField(
                "Key", key, { key = it }, "ABCD-EFGH-JKLM-NPQR",
                KeyboardOptions(KeyboardCapitalization.Characters, autoCorrect = false)
            )
            NeonButton("Save and connect", neon.green, Modifier.fillMaxWidth(), !busy) {
                viewModel.connect(address, key)
            }
        }
        NeonCard {
            Heading("Appearance")
            Row {
                for (mode in ThemeMode.entries) {
                    Row(
                        Modifier.weight(1f).selectable(mode == settings.theme, role = Role.RadioButton) {
                            viewModel.setTheme(mode)
                        }.padding(vertical = 12.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        RadioButton(mode == settings.theme, onClick = null)
                        Text(mode.title, color = neon.text)
                    }
                }
            }
        }
    }
}
