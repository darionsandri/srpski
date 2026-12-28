package com.srpski.app.ui.settings

import android.os.Build
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.RadioButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.srpski.app.SrpskiApp
import com.srpski.app.ui.components.ScreenHeader
import com.srpski.app.ui.components.ScreenPadding
import com.srpski.app.ui.components.SectionLabel
import com.srpski.app.ui.components.t
import com.srpski.app.platform.VoiceOption
import com.srpski.app.ui.theme.ThemeMode
import kotlinx.coroutines.launch

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SettingsScreen(
    app: SrpskiApp,
    onBack: () -> Unit,
    onOpenInterests: () -> Unit,
    onOpenPacks: () -> Unit,
    onOpenAchievements: () -> Unit
) {
    val scope = rememberCoroutineScope()
    val themeId by app.userPrefs.themeMode.collectAsState(initial = "system")
    val dynamic by app.userPrefs.dynamicColor.collectAsState(initial = false)
    val autoInstall by app.userPrefs.autoInstallForInterests.collectAsState(initial = true)
    var strict by remember { mutableStateOf(app.strictDiacritics) }
    val mode = ThemeMode.fromId(themeId)

    Column(
        Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(ScreenPadding)
    ) {
        ScreenHeader(t("Podešavanja", "Settings"), onBack = onBack)
        Spacer(Modifier.height(8.dp))

        SectionLabel(t("Izgled", "Appearance"))
        SettingsCard {
            Text(t("Tema", "Theme"), style = MaterialTheme.typography.titleMedium)
            Spacer(Modifier.height(10.dp))
            SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth()) {
                ThemeMode.entries.forEachIndexed { i, option ->
                    SegmentedButton(
                        selected = option == mode,
                        onClick = { scope.launch { app.userPrefs.setThemeMode(option.id) } },
                        shape = SegmentedButtonDefaults.itemShape(i, ThemeMode.entries.size),
                        label = { Text(themeLabel(option), maxLines = 1) }
                    )
                }
            }
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                Spacer(Modifier.height(8.dp))
                ToggleRow(
                    title = t("Boje pozadine", "Wallpaper colors"),
                    subtitle = t("Koristi boje telefona umesto Srpski palete", "Use your phone's Material You colors instead of the Srpski palette"),
                    checked = dynamic,
                    onChange = { scope.launch { app.userPrefs.setDynamicColor(it) } }
                )
            }
        }

        SectionLabel(t("Glas", "Voice"))
        SettingsCard {
            VoicePicker(app)
        }

        SectionLabel(t("Vežbanje", "Practice"))
        SettingsCard {
            ToggleRow(
                title = t("Strogi akcenti", "Strict accents"),
                subtitle = t("Traži č ć š ž đ u ukucanim odgovorima", "Count č ć š ž đ as required in typed answers"),
                checked = strict,
                onChange = {
                    strict = it
                    app.strictDiacritics = it
                }
            )
        }

        SectionLabel(t("Sadržaj", "Content"))
        SettingsCard {
            ToggleRow(
                title = t("Sam dodaj lekcije za moje teme", "Auto-add lessons for my interests"),
                subtitle = t("Preuzimaj nove tematske i video lekcije po mojim interesovanjima", "Download new topic and video lessons that match what you like"),
                checked = autoInstall,
                onChange = { scope.launch { app.userPrefs.setAutoInstallForInterests(it) } }
            )
            HorizontalDivider(Modifier.padding(vertical = 8.dp))
            LinkRow(t("Šta volim", "What I like"), t("Biraj i pojačaj teme", "Choose and boost topics"), onOpenInterests)
            HorizontalDivider(Modifier.padding(vertical = 8.dp))
            LinkRow(t("Paketi lekcija", "Lesson packs"), t("Instaliraj, ažuriraj ili ukloni preuzete lekcije", "Install, update or remove downloaded lessons"), onOpenPacks)
            HorizontalDivider(Modifier.padding(vertical = 8.dp))
            LinkRow(t("Trofeji", "Trophies"), t("Tvoja dosadašnja dostignuća", "Your achievements so far"), onOpenAchievements)
        }
        Spacer(Modifier.height(24.dp))
    }
}

@Composable
private fun SettingsCard(content: @Composable () -> Unit) {
    Surface(
        shape = MaterialTheme.shapes.medium,
        color = MaterialTheme.colorScheme.surfaceContainer,
        modifier = Modifier
            .fillMaxWidth()
            .padding(bottom = 8.dp)
    ) {
        Column(Modifier.padding(16.dp)) { content() }
    }
}

@Composable
private fun ToggleRow(title: String, subtitle: String, checked: Boolean, onChange: (Boolean) -> Unit) {
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f)) {
            Text(title, style = MaterialTheme.typography.titleMedium)
            Text(
                subtitle,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
        Spacer(Modifier.width(12.dp))
        Switch(checked = checked, onCheckedChange = onChange)
    }
}

@Composable
private fun LinkRow(title: String, subtitle: String, onClick: () -> Unit) {
    Column(
        Modifier
            .fillMaxWidth()
            .clickable(onClick = onClick)
            .padding(vertical = 4.dp)
    ) {
        Text(title, style = MaterialTheme.typography.titleMedium)
        Text(
            subtitle,
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
    }
}

@Composable
private fun themeLabel(mode: ThemeMode): String = when (mode) {
    ThemeMode.SYSTEM -> t("Sistem", "System")
    ThemeMode.LIGHT -> t("Svetla", "Light")
    ThemeMode.DARK -> t("Tamna", "Dark")
}

@Composable
private fun VoicePicker(app: SrpskiApp) {
    val scope = rememberCoroutineScope()
    val selectedId by app.userPrefs.audioVoice.collectAsState(initial = "auto")
    val selected = VoiceOption.fromId(selectedId)
    val options = listOf(
        VoiceOption.AUTO, VoiceOption.ELEVENLABS, VoiceOption.GOOGLE, VoiceOption.AZURE, VoiceOption.PHONE
    )
    Text(
        t("Ko izgovara srpske reči i rečenice", "Who speaks the Serbian words and sentences"),
        style = MaterialTheme.typography.bodySmall,
        color = MaterialTheme.colorScheme.onSurfaceVariant
    )
    Spacer(Modifier.height(4.dp))
    options.forEach { option ->
        val count = app.tts.clipCount(option)
        val available = option == VoiceOption.AUTO || option == VoiceOption.PHONE || count > 0
        Row(
            Modifier
                .fillMaxWidth()
                .clickable(enabled = available) {
                    scope.launch { app.userPrefs.setAudioVoice(option.id) }
                }
                .padding(vertical = 6.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            RadioButton(
                selected = option == selected,
                enabled = available,
                onClick = { scope.launch { app.userPrefs.setAudioVoice(option.id) } }
            )
            Column(Modifier.weight(1f)) {
                Text(voiceTitle(option), style = MaterialTheme.typography.titleMedium)
                Text(
                    voiceSubtitle(option, count, app.tts.autoResolved()),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
            TextButton(onClick = { app.tts.preview(option) }, enabled = available) {
                Text(t("Poslušaj", "Listen"))
            }
        }
    }
}

@Composable
private fun voiceTitle(option: VoiceOption): String = when (option) {
    VoiceOption.AUTO -> t("Najbolji dostupan", "Best available")
    VoiceOption.ELEVENLABS -> "ElevenLabs · Vuk"
    VoiceOption.GOOGLE -> "Google · Chirp 3 HD"
    VoiceOption.AZURE -> "Azure · Nicholas"
    VoiceOption.PHONE -> t("Glas telefona", "Phone voice")
}

@Composable
private fun voiceSubtitle(option: VoiceOption, count: Int, auto: VoiceOption): String = when (option) {
    VoiceOption.AUTO -> t("Sada: ", "Now: ") + voiceTitle(auto)
    VoiceOption.PHONE -> t("Uvek dostupan, bez interneta; kvalitet zavisi od telefona",
        "Always available, offline; quality depends on your phone")
    else -> if (count > 0) t("Snimaka: $count", "$count recordings")
    else t("Nije podešeno — pokreni „Generate audio“ na GitHub-u",
        "Not set up — run \"Generate audio\" on GitHub")
}
