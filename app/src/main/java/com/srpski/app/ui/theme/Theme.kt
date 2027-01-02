package com.srpski.app.ui.theme

import android.os.Build
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.dynamicDarkColorScheme
import androidx.compose.material3.dynamicLightColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.ReadOnlyComposable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/** User-selectable appearance. Stored by id in UserPrefs. */
enum class ThemeMode(val id: String, val label: String) {
    SYSTEM("system", "System"),
    LIGHT("light", "Light"),
    DARK("dark", "Dark");

    companion object {
        fun fromId(id: String?): ThemeMode = entries.firstOrNull { it.id == id } ?: SYSTEM
    }
}

// Serbian flag colours: plava (#0C4076) for primary actions, crvena (#C6363C)
// as the accent (streaks, highlights, the tricolor band), bela grounds.
// Zelena stays for correct answers: green = right is a learning convention.
val FlagRed = Color(0xFFC6363C)
val FlagBlue = Color(0xFF0C4076)
val FlagWhite = Color(0xFFFFFFFF)
private val Plava = FlagBlue
private val PlavaContainer = Color(0xFFD8E3F3)
private val PlavaNight = Color(0xFF9DC1EC)
private val PlavaNightContainer = Color(0xFF1C3A5C)
private val Crvena = Color(0xFFB3261E)
private val CrvenaNight = Color(0xFFF2B8B5)
private val Zelena = Color(0xFF2E7D32)
private val ZelenaNight = Color(0xFF8FD694)
private val Paper = Color(0xFFFAF8F5)
private val PaperVariant = Color(0xFFEDE9E3)
private val Ink = Color(0xFF1B1F24)
private val Night = Color(0xFF101418)
private val NightSurface = Color(0xFF181D23)
private val NightVariant = Color(0xFF262C34)

private val LightScheme = lightColorScheme(
    primary = Plava,
    onPrimary = Color.White,
    primaryContainer = PlavaContainer,
    onPrimaryContainer = Color(0xFF0B2747),
    secondary = Zelena,
    onSecondary = Color.White,
    secondaryContainer = Color(0xFFD6EED7),
    onSecondaryContainer = Color(0xFF0E3A12),
    tertiary = FlagRed,
    onTertiary = Color.White,
    tertiaryContainer = Color(0xFFFBDADB),
    onTertiaryContainer = Color(0xFF410006),
    error = Crvena,
    background = Paper,
    onBackground = Ink,
    surface = Paper,
    onSurface = Ink,
    surfaceVariant = PaperVariant,
    onSurfaceVariant = Color(0xFF4A4F57),
    surfaceContainerLowest = Color.White,
    surfaceContainerLow = Color(0xFFF6F3EE),
    surfaceContainer = Color(0xFFF1EDE7),
    surfaceContainerHigh = Color(0xFFEBE7E0),
    surfaceContainerHighest = Color(0xFFE5E0D9),
    outline = Color(0xFF7A7F87),
    outlineVariant = Color(0xFFD2CDC5)
)

private val DarkScheme = darkColorScheme(
    primary = PlavaNight,
    onPrimary = Color(0xFF07213F),
    primaryContainer = PlavaNightContainer,
    onPrimaryContainer = PlavaContainer,
    secondary = ZelenaNight,
    onSecondary = Color(0xFF00390A),
    secondaryContainer = Color(0xFF1F4D23),
    onSecondaryContainer = Color(0xFFD6EED7),
    tertiary = Color(0xFFFFB3B0),
    onTertiary = Color(0xFF5F1316),
    tertiaryContainer = Color(0xFF7E2327),
    onTertiaryContainer = Color(0xFFFFDAD8),
    error = CrvenaNight,
    background = Night,
    onBackground = Color(0xFFE3E6EA),
    surface = Night,
    onSurface = Color(0xFFE3E6EA),
    surfaceVariant = NightVariant,
    onSurfaceVariant = Color(0xFFB9C0C9),
    surfaceContainerLowest = Color(0xFF0B0E12),
    surfaceContainerLow = Color(0xFF151A1F),
    surfaceContainer = NightSurface,
    surfaceContainerHigh = Color(0xFF20262D),
    surfaceContainerHighest = Color(0xFF2A3038),
    outline = Color(0xFF8A929C),
    outlineVariant = Color(0xFF3A414A)
)

private val SrpskiTypography = Typography().run {
    copy(
        displaySmall = displaySmall.copy(fontWeight = FontWeight.Bold, letterSpacing = (-0.5).sp),
        headlineMedium = headlineMedium.copy(fontWeight = FontWeight.Bold, letterSpacing = (-0.25).sp),
        headlineSmall = headlineSmall.copy(fontWeight = FontWeight.SemiBold),
        titleLarge = titleLarge.copy(fontWeight = FontWeight.SemiBold),
        titleMedium = titleMedium.copy(fontWeight = FontWeight.SemiBold),
        labelLarge = labelLarge.copy(fontWeight = FontWeight.SemiBold),
        // Section eyebrows ("Your path", "For you") use labelMedium in caps.
        labelMedium = TextStyle(fontSize = 12.sp, fontWeight = FontWeight.Bold, letterSpacing = 1.2.sp)
    )
}

private val SrpskiShapes = Shapes(
    small = RoundedCornerShape(10.dp),
    medium = RoundedCornerShape(16.dp),
    large = RoundedCornerShape(24.dp)
)

/** Answer-feedback colors follow the active scheme so they stay legible in dark mode. */
val CorrectGreen: Color
    @Composable @ReadOnlyComposable get() = MaterialTheme.colorScheme.secondary

val WrongRed: Color
    @Composable @ReadOnlyComposable get() = MaterialTheme.colorScheme.error

@Composable
fun SrpskiTheme(
    mode: ThemeMode = ThemeMode.SYSTEM,
    dynamicColor: Boolean = false,
    content: @Composable () -> Unit
) {
    val dark = when (mode) {
        ThemeMode.SYSTEM -> isSystemInDarkTheme()
        ThemeMode.LIGHT -> false
        ThemeMode.DARK -> true
    }
    val scheme = when {
        dynamicColor && Build.VERSION.SDK_INT >= Build.VERSION_CODES.S -> {
            val ctx = LocalContext.current
            if (dark) dynamicDarkColorScheme(ctx) else dynamicLightColorScheme(ctx)
        }
        dark -> DarkScheme
        else -> LightScheme
    }
    MaterialTheme(
        colorScheme = scheme,
        typography = SrpskiTypography,
        shapes = SrpskiShapes,
        content = content
    )
}
