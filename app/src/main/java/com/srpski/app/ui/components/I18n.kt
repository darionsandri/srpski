package com.srpski.app.ui.components

import androidx.compose.runtime.Composable
import androidx.compose.runtime.ReadOnlyComposable
import androidx.compose.runtime.staticCompositionLocalOf

/** Interface language. Serbian (Latin) is the default; English is the "I'm lost" fallback. */
enum class UiLang { SR, EN }

val LocalUiLang = staticCompositionLocalOf { UiLang.SR }

/**
 * Pick the interface string for the current language. Strings live at the
 * call site in pairs so the Serbian and English never drift apart:
 *   Text(t("Proveri", "Check"))
 */
@Composable
@ReadOnlyComposable
fun t(sr: String, en: String): String = if (LocalUiLang.current == UiLang.SR) sr else en
