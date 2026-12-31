package com.gametimemanager.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import com.gametimemanager.ui.theme.LocalNeon

@Composable
fun PageTitle(text: String) = Text(text, color = LocalNeon.current.text, fontSize = 26.sp, fontWeight = FontWeight.Bold)

@Composable
fun Heading(text: String) = Text(text, color = LocalNeon.current.text, fontSize = 16.sp, fontWeight = FontWeight.Bold)

@Composable
fun NeonCard(modifier: Modifier = Modifier, content: @Composable ColumnScope.() -> Unit) {
    val neon = LocalNeon.current
    val shape = RoundedCornerShape(8.dp)
    Column(
        modifier.fillMaxWidth().background(neon.panel, shape).border(1.dp, neon.line, shape).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp),
        content = content
    )
}

/** Tinted button with a neon edge, like GlowButton in the Windows app. */
@Composable
fun NeonButton(
    text: String,
    color: Color,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    onClick: () -> Unit
) {
    val neon = LocalNeon.current
    val touch = remember { MutableInteractionSource() }
    val pressed by touch.collectIsPressedAsState()
    OutlinedButton(
        onClick = onClick,
        modifier = modifier.heightIn(min = 48.dp),
        enabled = enabled,
        shape = RoundedCornerShape(5.dp),
        border = BorderStroke(2.dp, if (enabled) color else neon.line),
        colors = ButtonDefaults.outlinedButtonColors(
            containerColor = if (pressed) neon.pressed(color) else neon.fill(color),
            contentColor = color,
            disabledContainerColor = Color.Transparent,
            disabledContentColor = neon.muted.copy(alpha = 0.6f)
        ),
        contentPadding = PaddingValues(horizontal = 8.dp, vertical = 8.dp),
        interactionSource = touch
    ) {
        Text(text, fontWeight = FontWeight.Bold, fontSize = 15.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
    }
}

@Composable
fun NeonField(
    label: String,
    value: String,
    onChange: (String) -> Unit,
    hint: String = "",
    keyboard: KeyboardOptions = KeyboardOptions.Default
) {
    val neon = LocalNeon.current
    OutlinedTextField(
        value = value,
        onValueChange = onChange,
        label = { Text(label) },
        placeholder = { Text(hint) },
        singleLine = true,
        keyboardOptions = keyboard,
        shape = RoundedCornerShape(5.dp),
        colors = OutlinedTextFieldDefaults.colors(
            focusedContainerColor = neon.field, unfocusedContainerColor = neon.field,
            focusedBorderColor = neon.cyan, unfocusedBorderColor = neon.line,
            focusedPlaceholderColor = neon.muted, unfocusedPlaceholderColor = neon.muted
        ),
        modifier = Modifier.fillMaxWidth()
    )
}

/** Choices as buttons that switch on and off, like the tag buttons in the Windows app. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun NeonChips(choices: List<String>, selected: List<String>, onClick: (String) -> Unit) {
    FlowRow(
        Modifier.heightIn(max = 200.dp).verticalScroll(rememberScrollState()),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        for (text in choices) NeonChip(text, text, text in selected) { onClick(text) }
    }
}

@Composable
private fun NeonChip(text: String, tag: String, on: Boolean, onClick: () -> Unit) {
    val neon = LocalNeon.current
    val shape = RoundedCornerShape(5.dp)
    Text(
        text,
        color = if (on) neon.text else neon.muted,
        modifier = Modifier.clip(shape).background(if (on) neon.pressed(neon.pink) else neon.field)
            .border(1.dp, if (on) neon.pink else neon.line, shape)
            .toggleable(on) { onClick() }.padding(horizontal = 12.dp, vertical = 11.dp)
            .semantics { contentDescription = tag }
    )
}

/** A row for each DLC: its name, then any% and 100%. [tags] holds those two tags for every DLC in turn. */
@Composable
fun DlcRows(tags: List<String>, selected: List<String>, onClick: (String) -> Unit) {
    Column(
        Modifier.heightIn(max = 200.dp).verticalScroll(rememberScrollState()),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        for (pair in tags.chunked(2)) {
            Row(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(pair[0].substringBeforeLast(" - "), Modifier.weight(1f), color = LocalNeon.current.text)
                for (tag in pair) NeonChip(tag.substringAfterLast(" - "), tag, tag in selected) { onClick(tag) }
            }
        }
    }
}

/** Dialog with a cyan edge, like GamerDialog in the Windows app. */
@Composable
fun NeonDialog(
    title: String,
    confirm: String,
    confirmColor: Color,
    onConfirm: () -> Unit,
    onDismiss: () -> Unit,
    content: @Composable ColumnScope.() -> Unit
) {
    val neon = LocalNeon.current
    val shape = RoundedCornerShape(8.dp)
    Dialog(onDismissRequest = onDismiss) {
        Column(
            Modifier.fillMaxWidth().background(neon.bg, shape).border(2.dp, neon.cyan, shape)
                .verticalScroll(rememberScrollState()).padding(22.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            Text(title.uppercase(), color = neon.text, fontSize = 20.sp, fontWeight = FontWeight.Bold)
            content()
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                NeonButton("Cancel", neon.muted, Modifier.weight(1f), onClick = onDismiss)
                NeonButton(confirm, confirmColor, Modifier.weight(1f)) {
                    onConfirm()
                    onDismiss()
                }
            }
        }
    }
}
