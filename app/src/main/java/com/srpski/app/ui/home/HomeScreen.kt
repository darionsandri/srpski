package com.srpski.app.ui.home

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material3.AssistChip
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.srpski.app.SrpskiApp
import com.srpski.app.data.model.UnitDef
import com.srpski.app.ui.LessonViewModel
import com.srpski.app.ui.components.EqualRow
import com.srpski.app.ui.components.SectionLabel
import com.srpski.app.ui.components.LocalUiLang
import com.srpski.app.ui.components.StatPill
import com.srpski.app.ui.components.UiLang
import com.srpski.app.ui.components.t
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import java.time.LocalTime

/**
 * Home: greeting + stats, quick actions, then three sections —
 * "Your path" (core units), "For you" (interest-subject lessons) and
 * "Watch & learn" (YouTube lessons), the last two ranked by interest weight.
 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun HomeScreen(
    app: SrpskiApp,
    onOpenLesson: (String) -> Unit,
    onOpenSettings: () -> Unit,
    onOpenInterests: () -> Unit,
    onOpenPacks: () -> Unit,
    onOpenAchievements: () -> Unit
) {
    val progress by app.progress.lessonProgressFlow().collectAsState(initial = emptyList())
    val installedPacks by app.contentSync.installedFlow().collectAsState(initial = emptyList())
    val weights by app.interests.observeAll().collectAsState(initial = emptyMap())
    val completedIds = progress.filter { it.completedCount > 0 }.map { it.lessonId }.toSet()
    val scope = rememberCoroutineScope()
    val lang = LocalUiLang.current

    var streak by remember { mutableIntStateOf(0) }
    var todayXp by remember { mutableIntStateOf(0) }
    var fetching by remember { mutableStateOf(false) }
    var fetchMessage by remember { mutableStateOf<String?>(null) }

    LaunchedEffect(progress) {
        streak = app.progress.currentStreak()
        todayXp = app.progress.todayXp()
    }

    // First open per process: quietly pull lessons for the user's interests.
    LaunchedEffect(Unit) {
        if (!app.autoInstallAttempted && app.userPrefs.autoInstallForInterests.first()) {
            app.autoInstallAttempted = true
            app.autoInstallMatchingPacks()
        }
    }

    // installedPacks is read so the lists recompose after a pack installs.
    val packsVersion = installedPacks.size
    val core = remember(packsVersion) { app.content.unitsOfKind(UnitDef.KIND_CORE) }
    val topicUnits = remember(packsVersion, weights) {
        rankByInterest(app.content.unitsOfKind(UnitDef.KIND_TOPIC), weights)
    }
    val videoUnits = remember(packsVersion, weights) {
        rankByInterest(app.content.unitsOfKind(UnitDef.KIND_VIDEO), weights)
    }
    val topicLabels = remember(lang) {
        app.topicMap.topics.associate { it.id to if (lang == UiLang.SR) (it.labelSr ?: it.label) else it.label }
    }

    fun isUnlocked(unit: UnitDef): Boolean = unit.requiresUnit == null ||
        app.content.lessonsForUnit(unit.requiresUnit).all { it.id in completedIds }

    fun fetchNow() {
        if (fetching) return
        fetching = true
        fetchMessage = null
        scope.launch {
            val n = app.autoInstallMatchingPacks()
            fetching = false
            fetchMessage = if (n > 0) {
                if (lang == UiLang.SR) "Dodato paketa lekcija: $n." else "Added $n lesson pack${if (n == 1) "" else "s"}."
            } else {
                if (lang == UiLang.SR) "Još nema ničeg novog za tvoje teme. Proveri posle sledećeg nedeljnog ažuriranja."
                else "Nothing new for your interests yet. Check back after the next weekly update."
            }
        }
    }

    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = androidx.compose.foundation.layout.PaddingValues(
            start = 20.dp, end = 20.dp, top = 8.dp, bottom = 32.dp
        ),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        item {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                androidx.compose.foundation.Image(
                    painter = androidx.compose.ui.res.painterResource(com.srpski.app.R.drawable.srpski_logo),
                    contentDescription = null,
                    modifier = Modifier.size(52.dp)
                )
                Spacer(Modifier.width(8.dp))
                Column(Modifier.weight(1f)) {
                    Text(
                        greeting(LocalUiLang.current),
                        style = MaterialTheme.typography.bodyLarge,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Text("Srpski", style = MaterialTheme.typography.headlineMedium)
                    com.srpski.app.ui.components.TricolorBand(Modifier.padding(top = 4.dp))
                }
                IconButton(onClick = onOpenSettings) {
                    Icon(Icons.Filled.Settings, contentDescription = t("Podešavanja", "Settings"))
                }
            }
        }
        item {
            EqualRow {
                StatPill("$streak", t("dana zaredom", "day streak"), Modifier.weight(1f))
                StatPill("$todayXp", t("XP danas", "XP today"), Modifier.weight(1f))
            }
        }
        item {
            // Chips wrap onto a second line on narrow phones instead of squashing.
            FlowRow(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                AssistChip(
                    onClick = { onOpenLesson(LessonViewModel.WEAK_WORDS_ID) },
                    label = { Text(t("Vežbaj slabe reči", "Practice weak words")) }
                )
                AssistChip(onClick = onOpenInterests, label = { Text(t("Šta volim", "What I like")) })
                AssistChip(onClick = onOpenPacks, label = { Text(t("Paketi", "Packs")) })
                AssistChip(onClick = onOpenAchievements, label = { Text(t("Trofeji", "Trophies")) })
            }
        }

        item { SectionLabel(t("Tvoj put", "Your path")) }
        items(core, key = { it.id }) { unit ->
            UnitCard(
                unit = unit,
                tag = unit.cefr,
                unlocked = isUnlocked(unit),
                lockedHint = t("Završi prethodnu celinu da otključaš", "Finish the previous unit to unlock"),
                lessons = app.content.lessonsForUnit(unit.id).map { it.id to it.title },
                completedIds = completedIds,
                onOpenLesson = onOpenLesson
            )
        }

        item { SectionLabel(t("Za tebe", "For you")) }
        if (topicUnits.isEmpty()) {
            item {
                EmptyCard(
                    t("Ovde se pojavljuju lekcije o temama koje izabereš u „Šta volim“.", "Topic lessons appear here for the subjects you pick in What I like."),
                    action = t("Izaberi teme", "Pick interests"),
                    onAction = onOpenInterests
                )
            }
        } else {
            items(topicUnits, key = { it.id }) { unit ->
                UnitCard(
                    unit = unit,
                    tag = unit.topics.firstNotNullOfOrNull { topicLabels[it] } ?: unit.cefr,
                    unlocked = isUnlocked(unit),
                    lockedHint = t("Završi Osnove 1 da otključaš", "Finish Osnove 1 to unlock"),
                    lessons = app.content.lessonsForUnit(unit.id).map { it.id to it.title },
                    completedIds = completedIds,
                    onOpenLesson = onOpenLesson
                )
            }
        }

        item { SectionLabel(t("Gledaj i uči", "Watch & learn")) }
        if (videoUnits.isEmpty()) {
            item {
                EmptyCard(
                    fetchMessage ?: t("Kratke lekcije od pravih srpskih YouTube snimaka, po tvojim interesovanjima.", "Short lessons built from real Serbian YouTube clips that match your interests."),
                    action = if (fetching) t("Tražim…", "Looking…") else t("Preuzmi video lekcije", "Get video lessons"),
                    onAction = ::fetchNow
                )
            }
        } else {
            items(videoUnits, key = { it.id }) { unit ->
                UnitCard(
                    unit = unit,
                    tag = unit.topics.firstNotNullOfOrNull { topicLabels[it] } ?: t("Video", "Video"),
                    unlocked = true,
                    lockedHint = "",
                    lessons = app.content.lessonsForUnit(unit.id).map { it.id to it.title },
                    completedIds = completedIds,
                    onOpenLesson = onOpenLesson
                )
            }
            item {
                OutlinedButton(onClick = ::fetchNow, enabled = !fetching, modifier = Modifier.fillMaxWidth()) {
                    Text(if (fetching) t("Tražim…", "Looking…") else t("Proveri nove video lekcije", "Check for new video lessons"))
                }
                fetchMessage?.let {
                    Text(
                        it,
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.padding(top = 6.dp)
                    )
                }
            }
        }
    }
}

@Composable
private fun UnitCard(
    unit: UnitDef,
    tag: String,
    unlocked: Boolean,
    lockedHint: String,
    lessons: List<Pair<String, String>>,
    completedIds: Set<String>,
    onOpenLesson: (String) -> Unit
) {
    val done = lessons.count { it.first in completedIds }
    Surface(
        shape = MaterialTheme.shapes.large,
        color = MaterialTheme.colorScheme.surfaceContainer,
        modifier = Modifier
            .fillMaxWidth()
            .alpha(if (unlocked) 1f else 0.6f)
    ) {
        Column(Modifier.padding(16.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    unit.title,
                    style = MaterialTheme.typography.titleLarge,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.weight(1f)
                )
                Spacer(Modifier.width(8.dp))
                Tag(tag)
            }
            if (unit.description.isNotBlank()) {
                Text(
                    unit.description,
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
            Text(
                t("Završeno $done od ${lessons.size}", "$done of ${lessons.size} done"),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(top = 2.dp)
            )
            Spacer(Modifier.height(10.dp))
            lessons.forEach { (id, title) ->
                LessonRow(
                    title = title,
                    done = id in completedIds,
                    enabled = unlocked,
                    onClick = { onOpenLesson(id) }
                )
            }
            if (!unlocked && lockedHint.isNotBlank()) {
                Text(
                    lockedHint,
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(top = 6.dp)
                )
            }
        }
    }
}

@Composable
private fun LessonRow(title: String, done: Boolean, enabled: Boolean, onClick: () -> Unit) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(vertical = 3.dp)
            .clip(MaterialTheme.shapes.small)
            .clickable(enabled = enabled, onClick = onClick)
            .padding(horizontal = 12.dp, vertical = 12.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Text(
            title,
            style = MaterialTheme.typography.bodyLarge,
            maxLines = 2,
            overflow = TextOverflow.Ellipsis,
            modifier = Modifier.weight(1f)
        )
        Spacer(Modifier.width(8.dp))
        Text(
            if (done) "✓" else t("Počni", "Start"),
            style = MaterialTheme.typography.labelLarge,
            color = if (done) MaterialTheme.colorScheme.secondary else MaterialTheme.colorScheme.primary
        )
    }
}

@Composable
private fun Tag(text: String) {
    Surface(
        shape = MaterialTheme.shapes.small,
        color = MaterialTheme.colorScheme.primaryContainer
    ) {
        Text(
            text,
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onPrimaryContainer,
            maxLines = 1,
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp)
        )
    }
}

@Composable
private fun EmptyCard(message: String, action: String, onAction: () -> Unit) {
    Surface(
        shape = MaterialTheme.shapes.large,
        color = MaterialTheme.colorScheme.surfaceContainerLow,
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(Modifier.padding(16.dp)) {
            Text(message, style = MaterialTheme.typography.bodyMedium)
            Spacer(Modifier.height(10.dp))
            FilledTonalButton(onClick = onAction) { Text(action, maxLines = 1) }
        }
    }
}

/** Highest interest weight among a unit's topics; ties keep authored order. */
internal fun rankByInterest(units: List<UnitDef>, weights: Map<String, Double>): List<UnitDef> =
    units.sortedByDescending { u -> u.topics.maxOfOrNull { weights[it] ?: 0.0 } ?: 0.0 }

/** The greeting stays Serbian in both modes — it's a tiny daily lesson. */
private fun greeting(lang: UiLang): String {
    val h = LocalTime.now().hour
    return when {
        h < 11 -> "Dobro jutro"
        h < 18 -> "Dobar dan"
        else -> "Dobro veče"
    }
}
