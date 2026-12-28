package com.srpski.app.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Close
import androidx.compose.material3.Button
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.boundsInParent
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.zIndex
import com.srpski.app.data.model.ExerciseDef
import com.srpski.app.domain.GradeResult
import com.srpski.app.ui.components.t
import com.srpski.app.ui.media.YouTubeClipPlayer
import com.srpski.app.ui.theme.CorrectGreen
import com.srpski.app.ui.theme.WrongRed

@Composable
fun LessonScreen(viewModel: LessonViewModel, onExit: () -> Unit) {
    val state by viewModel.state.collectAsState()

    if (state.finished) {
        LessonFinished(sessionXp = state.sessionXp, onExit = onExit)
        return
    }
    val exercise = state.current ?: return

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(start = 20.dp, end = 20.dp, top = 8.dp, bottom = 96.dp) // room for the SR/EN pill
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            IconButton(onClick = onExit) {
                Icon(Icons.Filled.Close, contentDescription = t("Izađi iz lekcije", "Leave lesson"))
            }
            Spacer(Modifier.width(4.dp))
            LinearProgressIndicator(
                progress = { state.progress },
                modifier = Modifier.weight(1f)
            )
        }
        Spacer(Modifier.height(20.dp))

        // key() resets per-exercise input state when the exercise changes
        androidx.compose.runtime.key(exercise.id, state.index) {
            when (exercise.type) {
                "multipleChoice", "fillBlank" -> ChoiceExercise(exercise, state, viewModel)
                "wordBank" -> WordBankExercise(exercise, state, viewModel)
                "typing" -> TypingExercise(exercise, state, viewModel)
                "listening" -> ListeningExercise(exercise, state, viewModel)
                "videoTranslate" -> VideoTranslateExercise(exercise, state, viewModel)
                "videoGist" -> VideoGistExercise(exercise, state, viewModel)
                "videoCloze" -> VideoClozeExercise(exercise, state, viewModel)
                "videoWatch" -> VideoWatchExercise(exercise, viewModel)
                "videoQuestion" -> VideoQuestionExercise(exercise, state, viewModel)
                else -> Text(t("Nepoznat tip vežbe: ", "Unsupported exercise type: ") + exercise.type)
            }
        }

        Spacer(Modifier.height(20.dp))
        val feedback = state.feedback
        if (exercise.type == "videoWatch") {
            // Nothing to grade: the watch step has its own "go to the questions" button.
        } else if (feedback == null) {
            // Available on every question: reveals the answer, schedules a review, no XP lost.
            TextButton(onClick = viewModel::dontKnow) { Text(t("Ne znam", "I don't know")) }
        } else {
            FeedbackPanel(feedback, onNext = viewModel::next)
        }
    }
}

@Composable
private fun Instruction(text: String) {
    Text(
        text,
        style = MaterialTheme.typography.labelLarge,
        color = MaterialTheme.colorScheme.onSurfaceVariant
    )
}

@Composable
private fun Prompt(exercise: ExerciseDef, viewModel: LessonViewModel) {
    val label = when {
        exercise.sentence != null -> t("Dopuni rečenicu", "Complete the sentence")
        exercise.promptSr != null -> t("Prevedi na engleski", "Translate to English")
        else -> t("Prevedi na srpski", "Translate to Serbian")
    }
    Instruction(label)
    Spacer(Modifier.height(8.dp))
    val text = exercise.sentence ?: exercise.promptSr ?: exercise.promptEn ?: ""
    Text(text, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.SemiBold)
    if (exercise.promptSr != null) {
        Spacer(Modifier.height(8.dp))
        OutlinedButton(onClick = { viewModel.speak(exercise.promptSr) }) { Text(t("Pusti zvuk", "Play audio")) }
    }
    Spacer(Modifier.height(20.dp))
}

@Composable
private fun ChoiceList(options: List<String>, state: LessonUiState, viewModel: LessonViewModel) {
    options.forEachIndexed { i, option ->
        OutlinedButton(
            onClick = { if (state.feedback == null) viewModel.submitChoice(i) },
            modifier = Modifier
                .fillMaxWidth()
                .padding(vertical = 4.dp)
        ) { Text(option) }
    }
}

@Composable
private fun ChoiceExercise(exercise: ExerciseDef, state: LessonUiState, viewModel: LessonViewModel) {
    Prompt(exercise, viewModel)
    ChoiceList(exercise.options, state, viewModel)
}

/**
 * Word bank: tap a bank word to add it to the answer; in the answer, drag a
 * word onto another word's spot to move it there, or tap it to send it back.
 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun WordBankExercise(exercise: ExerciseDef, state: LessonUiState, viewModel: LessonViewModel) {
    var chosen by remember { mutableStateOf(listOf<Int>()) }
    val locked = state.feedback != null
    Prompt(exercise, viewModel)

    Surface(
        shape = MaterialTheme.shapes.medium,
        color = MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.5f),
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
        modifier = Modifier
            .fillMaxWidth()
            .heightIn(min = 72.dp)
    ) {
        if (chosen.isEmpty()) {
            Text(
                t("Dodirni reči ispod da složiš odgovor", "Tap the words below to build your answer"),
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(16.dp)
            )
        } else {
            ReorderableTiles(
                labels = exercise.tiles,
                order = chosen,
                enabled = !locked,
                onReorder = { chosen = it },
                onRemove = { id -> chosen = chosen - id },
                modifier = Modifier.padding(10.dp)
            )
        }
    }
    if (chosen.size > 1 && !locked) {
        Text(
            t("Prevuci reč da promeniš redosled · dodirni da je vratiš", "Drag a word to reorder · tap to remove"),
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(top = 6.dp)
        )
    }
    Spacer(Modifier.height(16.dp))
    FlowRow(
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        exercise.tiles.forEachIndexed { i, tile ->
            val used = i in chosen
            WordTile(
                label = tile,
                modifier = Modifier.alpha(if (used) 0.35f else 1f),
                onClick = if (!used && !locked) ({ chosen = chosen + i }) else null
            )
        }
    }
    Spacer(Modifier.height(16.dp))
    Button(
        enabled = chosen.isNotEmpty() && !locked,
        onClick = { viewModel.submitText(chosen.joinToString(" ") { exercise.tiles[it] }) }
    ) { Text(t("Proveri", "Check")) }
}

/**
 * Answer tiles in a wrapping row. Dragging a tile shows it under your finger;
 * releasing it over another tile moves it into that tile's position. Works
 * across wrapped lines because positions are compared in the row's own space.
 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun ReorderableTiles(
    labels: List<String>,
    order: List<Int>,
    enabled: Boolean,
    onReorder: (List<Int>) -> Unit,
    onRemove: (Int) -> Unit,
    modifier: Modifier = Modifier
) {
    val bounds = remember { mutableStateMapOf<Int, Rect>() }
    var draggingId by remember { mutableStateOf<Int?>(null) }
    var dragOffset by remember { mutableStateOf(Offset.Zero) }
    var targetId by remember { mutableStateOf<Int?>(null) }
    val currentOrder by rememberUpdatedState(order)
    val currentOnReorder by rememberUpdatedState(onReorder)

    fun tileUnder(point: Offset, except: Int): Int? =
        currentOrder.firstOrNull { it != except && bounds[it]?.contains(point) == true }

    FlowRow(
        modifier = modifier,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        order.forEach { id ->
            val isDragging = draggingId == id
            WordTile(
                label = labels[id],
                highlighted = targetId == id,
                elevated = isDragging,
                onClick = if (enabled) ({ onRemove(id) }) else null,
                modifier = Modifier
                    .onGloballyPositioned { bounds[id] = it.boundsInParent() }
                    .zIndex(if (isDragging) 1f else 0f)
                    .graphicsLayer {
                        if (isDragging) {
                            translationX = dragOffset.x
                            translationY = dragOffset.y
                        }
                    }
                    .pointerInput(id, enabled) {
                        if (!enabled) return@pointerInput
                        detectDragGestures(
                            onDragStart = {
                                draggingId = id
                                dragOffset = Offset.Zero
                            },
                            onDrag = { change, amount ->
                                change.consume()
                                dragOffset += amount
                                val center = bounds[id]?.center?.plus(dragOffset)
                                targetId = center?.let { tileUnder(it, id) }
                            },
                            onDragEnd = {
                                val target = targetId
                                if (target != null) {
                                    currentOnReorder(moveTo(currentOrder, id, target))
                                }
                                draggingId = null
                                targetId = null
                                dragOffset = Offset.Zero
                            },
                            onDragCancel = {
                                draggingId = null
                                targetId = null
                                dragOffset = Offset.Zero
                            }
                        )
                    }
            )
        }
    }
}

/** Moves [id] into the position currently held by [target]. */
internal fun moveTo(order: List<Int>, id: Int, target: Int): List<Int> {
    val to = order.indexOf(target)
    if (to < 0 || id !in order) return order
    val without = order.filter { it != id }
    val result = without.toMutableList()
    result.add(to.coerceAtMost(result.size), id)
    return result
}

@Composable
private fun WordTile(
    label: String,
    modifier: Modifier = Modifier,
    highlighted: Boolean = false,
    elevated: Boolean = false,
    onClick: (() -> Unit)?
) {
    val border = BorderStroke(
        if (highlighted) 2.dp else 1.dp,
        if (highlighted) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outline
    )
    val content: @Composable () -> Unit = {
        Text(
            label,
            style = MaterialTheme.typography.titleMedium,
            modifier = Modifier.padding(horizontal = 14.dp, vertical = 10.dp)
        )
    }
    if (onClick != null) {
        Surface(
            onClick = onClick,
            shape = MaterialTheme.shapes.small,
            color = MaterialTheme.colorScheme.surface,
            border = border,
            shadowElevation = if (elevated) 6.dp else 0.dp,
            modifier = modifier,
            content = content
        )
    } else {
        Surface(
            shape = MaterialTheme.shapes.small,
            color = MaterialTheme.colorScheme.surface,
            border = border,
            shadowElevation = if (elevated) 6.dp else 0.dp,
            modifier = modifier,
            content = content
        )
    }
}

@Composable
private fun AnswerField(state: LessonUiState, label: String, onSubmit: (String) -> Unit) {
    var input by remember { mutableStateOf("") }
    OutlinedTextField(
        value = input,
        onValueChange = { input = it },
        modifier = Modifier.fillMaxWidth(),
        label = { Text(label) },
        enabled = state.feedback == null
    )
    Spacer(Modifier.height(12.dp))
    Button(
        enabled = input.isNotBlank() && state.feedback == null,
        onClick = { onSubmit(input) }
    ) { Text(t("Proveri", "Check")) }
}

@Composable
private fun TypingExercise(exercise: ExerciseDef, state: LessonUiState, viewModel: LessonViewModel) {
    Prompt(exercise, viewModel)
    val label = if (exercise.promptSr != null) t("Piši na engleskom", "Type in English")
    else t("Piši na srpskom", "Type in Serbian")
    AnswerField(state, label, viewModel::submitText)
}

@Composable
private fun ListeningExercise(exercise: ExerciseDef, state: LessonUiState, viewModel: LessonViewModel) {
    Instruction(t("Napiši šta čuješ", "Type what you hear"))
    Spacer(Modifier.height(12.dp))
    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        Button(onClick = { exercise.audioText?.let { viewModel.speak(it) } }) { Text(t("Pusti", "Play")) }
        OutlinedButton(onClick = { exercise.audioText?.let { viewModel.speak(it, slow = true) } }) {
            Text(t("Sporije", "Slow"))
        }
    }
    Spacer(Modifier.height(16.dp))
    AnswerField(state, t("Piši na srpskom", "Type in Serbian"), viewModel::submitText)
}

@Composable
private fun VideoTranslateExercise(exercise: ExerciseDef, state: LessonUiState, viewModel: LessonViewModel) {
    val videoId = exercise.youtubeId
    if (videoId == null) { Text(t("Nedostaje video", "Missing video reference")); return }
    Instruction(t("Napiši šta čuješ u snimku", "Type what you hear in the clip"))
    Spacer(Modifier.height(12.dp))
    YouTubeClipPlayer(videoId = videoId, startSec = exercise.startSec, endSec = exercise.endSec)
    Spacer(Modifier.height(16.dp))
    AnswerField(state, t("Piši na srpskom", "Type in Serbian"), viewModel::submitText)
}

@Composable
private fun VideoGistExercise(exercise: ExerciseDef, state: LessonUiState, viewModel: LessonViewModel) {
    val videoId = exercise.youtubeId
    if (videoId == null) { Text(t("Nedostaje video", "Missing video reference")); return }
    Instruction(t("Pogledaj snimak i odgovori", "Watch the clip and answer"))
    Spacer(Modifier.height(8.dp))
    Text(
        exercise.promptSr ?: exercise.promptEn ?: t("O čemu je ovaj snimak?", "What is this clip about?"),
        style = MaterialTheme.typography.titleLarge
    )
    Spacer(Modifier.height(12.dp))
    YouTubeClipPlayer(videoId = videoId, startSec = exercise.startSec, endSec = exercise.endSec)
    Spacer(Modifier.height(16.dp))
    ChoiceList(exercise.options, state, viewModel)
}

@Composable
private fun VideoClozeExercise(exercise: ExerciseDef, state: LessonUiState, viewModel: LessonViewModel) {
    val videoId = exercise.youtubeId
    if (videoId == null) { Text(t("Nedostaje video", "Missing video reference")); return }
    Instruction(t("Upiši reč koja nedostaje", "Fill in the missing word"))
    Spacer(Modifier.height(12.dp))
    YouTubeClipPlayer(videoId = videoId, startSec = exercise.startSec, endSec = exercise.endSec)
    Spacer(Modifier.height(16.dp))
    val transcript = exercise.transcriptSr ?: exercise.sentence.orEmpty()
    if (transcript.isNotBlank()) {
        Surface(
            shape = MaterialTheme.shapes.medium,
            color = MaterialTheme.colorScheme.surfaceVariant,
            modifier = Modifier.fillMaxWidth()
        ) {
            Text(
                transcript,
                modifier = Modifier.padding(12.dp),
                style = MaterialTheme.typography.bodyLarge
            )
        }
        Spacer(Modifier.height(12.dp))
    }
    AnswerField(state, t("Reč koja nedostaje", "Missing word"), viewModel::submitText)
}

/** Watch a 1–3 minute stretch, optionally with the Serbian captions, then go to the questions. */
@Composable
private fun VideoWatchExercise(exercise: ExerciseDef, viewModel: LessonViewModel) {
    val videoId = exercise.youtubeId
    if (videoId == null) { Text(t("Nedostaje video", "Missing video reference")); return }
    val seconds = ((exercise.endSec ?: 0) - (exercise.startSec ?: 0)).coerceAtLeast(0)
    val length = "%d:%02d".format(seconds / 60, seconds % 60)
    Instruction(t("Pogledaj i odgovori", "Watch and answer"))
    Spacer(Modifier.height(6.dp))
    Text(
        t("Pogledaj snimak ($length), pa odgovori na pitanja o njemu.",
            "Watch the clip ($length), then answer questions about it."),
        style = MaterialTheme.typography.titleMedium
    )
    Spacer(Modifier.height(12.dp))
    YouTubeClipPlayer(videoId = videoId, startSec = exercise.startSec, endSec = exercise.endSec)
    val transcript = exercise.transcriptSr.orEmpty()
    if (transcript.isNotBlank()) {
        var showText by remember { mutableStateOf(false) }
        Spacer(Modifier.height(8.dp))
        TextButton(onClick = { showText = !showText }) {
            Text(if (showText) t("Sakrij tekst", "Hide captions") else t("Prikaži tekst", "Show captions"))
        }
        if (showText) {
            Surface(
                shape = MaterialTheme.shapes.medium,
                color = MaterialTheme.colorScheme.surfaceVariant,
                modifier = Modifier.fillMaxWidth()
            ) {
                Text(transcript, modifier = Modifier.padding(12.dp), style = MaterialTheme.typography.bodyLarge)
            }
        }
    }
    Spacer(Modifier.height(16.dp))
    Button(onClick = viewModel::next) { Text(t("Na pitanja", "Go to the questions")) }
}

/** A question about the stretch watched before; the clip can be replayed inline. */
@Composable
private fun VideoQuestionExercise(exercise: ExerciseDef, state: LessonUiState, viewModel: LessonViewModel) {
    Instruction(t("Pitanje o snimku", "Question about the video"))
    Spacer(Modifier.height(8.dp))
    Text(
        t(exercise.promptSr ?: exercise.promptEn.orEmpty(), exercise.promptEn ?: exercise.promptSr.orEmpty()),
        style = MaterialTheme.typography.titleLarge
    )
    val videoId = exercise.youtubeId
    if (videoId != null) {
        var rewatch by remember { mutableStateOf(false) }
        TextButton(onClick = { rewatch = !rewatch }) {
            Text(if (rewatch) t("Sakrij snimak", "Hide video") else t("Pogledaj ponovo", "Watch again"))
        }
        if (rewatch) {
            YouTubeClipPlayer(videoId = videoId, startSec = exercise.startSec, endSec = exercise.endSec)
            Spacer(Modifier.height(8.dp))
        }
    }
    Spacer(Modifier.height(8.dp))
    ChoiceList(exercise.options, state, viewModel)
}

@Composable
private fun FeedbackPanel(feedback: Feedback, onNext: () -> Unit) {
    val (color, headline) = when {
        feedback.skipped ->
            MaterialTheme.colorScheme.tertiary to t("Nema veze — evo odgovora. Vratiće se uskoro.", "No problem — here's the answer. It'll come back soon.")
        feedback.result == GradeResult.CORRECT -> CorrectGreen to t("Tačno!", "Correct!")
        feedback.result == GradeResult.CORRECT_TYPO ->
            CorrectGreen to t("Tačno — pazi na malu grešku u kucanju.", "Correct — watch the small typo.")
        feedback.result == GradeResult.CORRECT_ACCENTS ->
            CorrectGreen to t("Tačno — pazi na akcente.", "Correct — pay attention to the accents.")
        feedback.accentHint -> WrongRed to t("Skoro — ovde su akcenti važni.", "Almost — the accents matter here.")
        else -> WrongRed to t("Nije baš.", "Not quite.")
    }
    Surface(
        shape = MaterialTheme.shapes.medium,
        color = color.copy(alpha = 0.14f),
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(Modifier.padding(16.dp)) {
            Text(headline, color = color, fontWeight = FontWeight.Bold)
            Spacer(Modifier.height(4.dp))
            Text(t("Odgovor: ", "Answer: ") + feedback.correctAnswer, style = MaterialTheme.typography.bodyLarge)
            Spacer(Modifier.height(12.dp))
            Button(onClick = onNext) { Text(t("Nastavi", "Continue")) }
        }
    }
}

@Composable
private fun LessonFinished(sessionXp: Int, onExit: () -> Unit) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(32.dp),
        verticalArrangement = Arrangement.Center,
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Text("Bravo!", style = MaterialTheme.typography.displaySmall)
        Spacer(Modifier.height(8.dp))
        Text("+$sessionXp XP", style = MaterialTheme.typography.titleLarge)
        Spacer(Modifier.height(24.dp))
        Button(onClick = onExit) { Text(t("Nazad na lekcije", "Back to lessons")) }
    }
}
