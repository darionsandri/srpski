package com.srpski.app.data

import android.content.Context
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

private val Context.dataStore by preferencesDataStore(name = "user_prefs")

/**
 * DataStore-backed preferences. Replaces the legacy SharedPreferences("settings")
 * for anything new (onboarding, sync cadence, appearance). `strictDiacritics` stays
 * on the legacy store for now to avoid surprising existing users; see SrpskiApp.
 */
class UserPrefs(private val context: Context) {

    val onboardingComplete: Flow<Boolean> = context.dataStore.data.map { it[KEY_ONBOARDING_DONE] ?: false }
    val autoCheckPacks: Flow<Boolean> = context.dataStore.data.map { it[KEY_AUTO_CHECK] ?: true }

    /** "system" | "light" | "dark" — see ui.theme.ThemeMode. */
    val themeMode: Flow<String> = context.dataStore.data.map { it[KEY_THEME_MODE] ?: "system" }

    /** Material You wallpaper colors (Android 12+). Off by default so the app keeps its own palette. */
    val dynamicColor: Flow<Boolean> = context.dataStore.data.map { it[KEY_DYNAMIC_COLOR] ?: false }

    /** Install video/topic packs that match the user's interests without asking. */
    val autoInstallForInterests: Flow<Boolean> = context.dataStore.data.map { it[KEY_AUTO_INSTALL] ?: true }

    /** Voice for spoken Serbian: "auto" | "elevenlabs" | "google" | "azure" | "phone". */
    val audioVoice: Flow<String> = context.dataStore.data.map { it[KEY_AUDIO_VOICE] ?: "auto" }

    suspend fun setAudioVoice(id: String) {
        context.dataStore.edit { it[KEY_AUDIO_VOICE] = id }
    }

    /** Interface language: "sr" (default, Latin script) or "en". Lesson content is unaffected. */
    val uiLanguage: Flow<String> = context.dataStore.data.map { it[KEY_UI_LANG] ?: "sr" }

    suspend fun setUiLanguage(code: String) {
        context.dataStore.edit { it[KEY_UI_LANG] = code }
    }

    suspend fun markOnboardingComplete() {
        context.dataStore.edit { it[KEY_ONBOARDING_DONE] = true }
    }

    suspend fun setAutoCheckPacks(enabled: Boolean) {
        context.dataStore.edit { it[KEY_AUTO_CHECK] = enabled }
    }

    suspend fun setThemeMode(id: String) {
        context.dataStore.edit { it[KEY_THEME_MODE] = id }
    }

    suspend fun setDynamicColor(enabled: Boolean) {
        context.dataStore.edit { it[KEY_DYNAMIC_COLOR] = enabled }
    }

    suspend fun setAutoInstallForInterests(enabled: Boolean) {
        context.dataStore.edit { it[KEY_AUTO_INSTALL] = enabled }
    }

    companion object {
        private val KEY_ONBOARDING_DONE: Preferences.Key<Boolean> = booleanPreferencesKey("onboarding_done")
        private val KEY_AUTO_CHECK: Preferences.Key<Boolean> = booleanPreferencesKey("auto_check_packs")
        private val KEY_THEME_MODE: Preferences.Key<String> = stringPreferencesKey("theme_mode")
        private val KEY_DYNAMIC_COLOR: Preferences.Key<Boolean> = booleanPreferencesKey("dynamic_color")
        private val KEY_AUDIO_VOICE: Preferences.Key<String> = stringPreferencesKey("audio_voice")
        private val KEY_UI_LANG: Preferences.Key<String> = stringPreferencesKey("ui_language")
        private val KEY_AUTO_INSTALL: Preferences.Key<Boolean> = booleanPreferencesKey("auto_install_for_interests")
    }
}
