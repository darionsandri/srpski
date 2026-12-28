package com.srpski.app.ui

import com.srpski.app.data.ContentSync
import com.srpski.app.data.model.PackSummary
import com.srpski.app.data.model.UnitDef
import com.srpski.app.ui.home.rankByInterest
import org.junit.Assert.assertEquals
import org.junit.Test

class UiLogicTest {

    @Test fun moveToShiftsTileForward() {
        assertEquals(listOf(1, 2, 0, 3), moveTo(listOf(0, 1, 2, 3), id = 0, target = 2))
    }

    @Test fun moveToShiftsTileBackward() {
        assertEquals(listOf(3, 0, 1, 2), moveTo(listOf(0, 1, 2, 3), id = 3, target = 0))
    }

    @Test fun moveToIgnoresUnknownTarget() {
        assertEquals(listOf(0, 1), moveTo(listOf(0, 1), id = 0, target = 9))
    }

    @Test fun rankByInterestPutsStrongestTopicFirst() {
        val units = listOf(
            unit("food", "food"), unit("sport", "sport"), unit("music", "music")
        )
        val ranked = rankByInterest(units, mapOf("sport" to 0.9, "music" to 0.4, "food" to 0.05))
        assertEquals(listOf("sport", "music", "food"), ranked.map { it.id })
    }

    @Test fun selectForTopicsSkipsUpToDateAndUnrelatedPacks() {
        val packs = listOf(
            available("yt-sport", listOf("sport"), version = 2, installed = 1),  // update
            available("yt-food", listOf("food"), version = 1, installed = 1),    // current
            available("yt-music", listOf("music"), version = 1, installed = null), // new, unwanted
            available("yt-travel", listOf("travel"), version = 1, installed = null) // new, wanted
        )
        val picked = ContentSync.selectForTopics(packs, setOf("sport", "food", "travel"))
        assertEquals(listOf("yt-sport", "yt-travel"), picked.map { it.summary.id })
    }

    private fun unit(id: String, topic: String) =
        UnitDef(id = id, title = id, cefr = "A1", lessons = emptyList(), kind = UnitDef.KIND_TOPIC, topics = listOf(topic))

    private fun available(id: String, topics: List<String>, version: Int, installed: Int?) =
        ContentSync.AvailablePack(
            PackSummary(
                id = id, title = id, cefr = "A1", version = version, sizeBytes = 1,
                sha256 = "", url = "https://example.com/$id/manifest.json", topics = topics
            ),
            installed
        )
}
