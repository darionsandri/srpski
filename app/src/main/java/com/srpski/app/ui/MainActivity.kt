package com.srpski.app.ui

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.NavHostController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import com.srpski.app.SrpskiApp
import com.srpski.app.ui.achievements.AchievementsScreen
import com.srpski.app.ui.onboarding.InterestsEditorScreen
import com.srpski.app.ui.onboarding.OnboardingScreen
import com.srpski.app.ui.packs.PacksScreen
import com.srpski.app.ui.share.ShareIngestScreen
import com.srpski.app.ui.share.ShareIngestViewModel
import com.srpski.app.ui.components.LocalUiLang
import com.srpski.app.ui.components.UiLang
import com.srpski.app.ui.home.HomeScreen
import com.srpski.app.ui.settings.SettingsScreen
import com.srpski.app.ui.theme.SrpskiTheme
import com.srpski.app.ui.theme.ThemeMode
import kotlinx.coroutines.launch

class MainActivity : ComponentActivity() {
    private var pendingShareText by mutableStateOf<String?>(null)

    override fun onCreate(savedInstanceState: Bundle?) {
        // Android 15 (targetSdk 35) always draws behind the system bars; opt in
        // explicitly and pad the root for them so nothing sits under the status
        // bar, the gesture bar or a camera cutout.
        enableEdgeToEdge()
        super.onCreate(savedInstanceState)
        pendingShareText = extractShareText(intent)
        val app = application as SrpskiApp
        setContent {
            val themeId by app.userPrefs.themeMode.collectAsState(initial = "system")
            val dynamic by app.userPrefs.dynamicColor.collectAsState(initial = false)
            val langCode by app.userPrefs.uiLanguage.collectAsState(initial = "sr")
            val lang = if (langCode == "en") UiLang.EN else UiLang.SR
            val scope = rememberCoroutineScope()
            SrpskiTheme(mode = ThemeMode.fromId(themeId), dynamicColor = dynamic) {
                CompositionLocalProvider(LocalUiLang provides lang) {
                    Surface(color = MaterialTheme.colorScheme.background, modifier = Modifier.fillMaxSize()) {
                        Box(
                            Modifier
                                .fillMaxSize()
                                .windowInsetsPadding(WindowInsets.safeDrawing)
                        ) {
                            AppNav(app, pendingShareText, onShareConsumed = { pendingShareText = null })
                            LanguageToggle(
                                lang = lang,
                                onToggle = {
                                    scope.launch {
                                        app.userPrefs.setUiLanguage(if (lang == UiLang.SR) "en" else "sr")
                                    }
                                },
                                modifier = Modifier
                                    .align(Alignment.BottomEnd)
                                    .padding(end = 16.dp, bottom = 16.dp)
                            )
                        }
                    }
                }
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        pendingShareText = extractShareText(intent)
    }

    private fun extractShareText(intent: Intent?): String? {
        if (intent == null || intent.action != Intent.ACTION_SEND) return null
        val text = intent.getStringExtra(Intent.EXTRA_TEXT)
        if (!text.isNullOrBlank()) return text.trim()
        val uri = intent.getParcelableExtra<Uri>(Intent.EXTRA_STREAM)
        return uri?.toString()
    }
}

/** Bottom-right SR/EN pill: flips every interface label between Serbian and English. */
@Composable
private fun LanguageToggle(lang: UiLang, onToggle: () -> Unit, modifier: Modifier = Modifier) {
    Surface(
        onClick = onToggle,
        shape = MaterialTheme.shapes.large,
        color = MaterialTheme.colorScheme.inverseSurface,
        contentColor = MaterialTheme.colorScheme.inverseOnSurface,
        shadowElevation = 4.dp,
        modifier = modifier.semantics {
            contentDescription = if (lang == UiLang.SR) "Switch interface to English" else "Prebaci na srpski"
        }
    ) {
        Text(
            if (lang == UiLang.SR) "SR → EN" else "EN → SR",
            style = MaterialTheme.typography.labelLarge,
            modifier = Modifier.padding(horizontal = 14.dp, vertical = 10.dp)
        )
    }
}

@Composable
fun AppNav(
    app: SrpskiApp,
    initialShareText: String?,
    onShareConsumed: () -> Unit
) {
    val nav = rememberNavController()
    val onboardingDone by app.userPrefs.onboardingComplete.collectAsState(initial = null)
    val scope = rememberCoroutineScope()

    LaunchedEffect(onboardingDone) {
        // Route first-launch users to onboarding before anything else runs.
        val done = onboardingDone ?: return@LaunchedEffect
        if (!done && nav.currentDestination?.route != "onboarding") {
            nav.navigate("onboarding") {
                popUpTo("tree") { inclusive = false }
                launchSingleTop = true
            }
        }
    }

    LaunchedEffect(initialShareText, onboardingDone) {
        val text = initialShareText ?: return@LaunchedEffect
        if (onboardingDone != true) return@LaunchedEffect
        val encoded = Uri.encode(text)
        nav.navigate("share?text=$encoded")
        onShareConsumed()
    }

    NavHost(navController = nav, startDestination = "tree") {
        composable("tree") {
            HomeScreen(
                app = app,
                onOpenLesson = { lessonId -> nav.navigate("lesson/$lessonId") },
                onOpenSettings = { nav.navigate("settings") },
                onOpenInterests = { nav.navigate("interests") },
                onOpenPacks = { nav.navigate("packs") },
                onOpenAchievements = { nav.navigate("achievements") }
            )
        }
        composable("settings") {
            SettingsScreen(
                app = app,
                onBack = { nav.popBackStack() },
                onOpenInterests = { nav.navigate("interests") },
                onOpenPacks = { nav.navigate("packs") },
                onOpenAchievements = { nav.navigate("achievements") }
            )
        }
        composable("lesson/{lessonId}") { backStack ->
            val lessonId = backStack.arguments?.getString("lessonId") ?: return@composable
            val vm: LessonViewModel = viewModel(
                key = lessonId,
                factory = lessonViewModelFactory(app, lessonId)
            )
            LessonScreen(viewModel = vm, onExit = { nav.popBackStack() })
        }
        composable("share?text={text}") { backStack ->
            val text = backStack.arguments?.getString("text").orEmpty()
            val vm: ShareIngestViewModel = viewModel(
                key = "share-$text",
                factory = shareIngestFactory(app)
            )
            ShareIngestScreen(viewModel = vm, rawText = text, onExit = { nav.popBackStack() })
        }
        composable("onboarding") {
            OnboardingScreen(
                topics = app.topicMap.topics,
                onFinish = { picked ->
                    scope.launch {
                        app.interests.seed(app.topicMap, picked)
                        app.userPrefs.markOnboardingComplete()
                        goToTree(nav)
                    }
                }
            )
        }
        composable("interests") {
            InterestsEditorScreen(app = app, onExit = { nav.popBackStack() })
        }
        composable("packs") {
            PacksScreen(app = app, onExit = { nav.popBackStack() })
        }
        composable("achievements") {
            AchievementsScreen(app = app, onExit = { nav.popBackStack() })
        }
    }
}

private fun goToTree(nav: NavHostController) {
    nav.navigate("tree") {
        popUpTo("tree") { inclusive = true }
        launchSingleTop = true
    }
}

private fun lessonViewModelFactory(app: SrpskiApp, lessonId: String) =
    object : ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T : ViewModel> create(modelClass: Class<T>): T =
            LessonViewModel(app, lessonId) as T
    }

private fun shareIngestFactory(app: SrpskiApp) =
    object : ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T : ViewModel> create(modelClass: Class<T>): T =
            ShareIngestViewModel(app, app.sharedMedia) as T
    }
