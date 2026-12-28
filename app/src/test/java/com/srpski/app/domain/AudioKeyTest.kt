package com.srpski.app.domain

import com.srpski.app.platform.Tts
import org.junit.Assert.assertEquals
import org.junit.Test

/** Must stay in sync with tools/audio/generate_audio.py audio_key(). */
class AudioKeyTest {
    @Test fun matchesGeneratorKey() {
        assertEquals("0b8dc9dfc5c77fe3", Tts.audioKey("Dobro veče!"))
        assertEquals("0b8dc9dfc5c77fe3", Tts.audioKey("  dobro   VEČE "))
    }
}

class PreviewKeyTest {
    /** generate_audio.py renders PREVIEW_TEXT under this key for every provider. */
    @Test fun previewSentenceKeyMatchesGenerator() {
        assertEquals("a14019ce3a3d1bc0", Tts.audioKey(Tts.PREVIEW_TEXT))
    }
}
