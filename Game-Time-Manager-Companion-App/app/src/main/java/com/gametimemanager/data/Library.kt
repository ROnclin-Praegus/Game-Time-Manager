package com.gametimemanager.data

/** The games, DLCs and tags of the Windows app; the phone only keeps a copy to choose from. */
data class Library(val games: List<LibraryGame> = emptyList(), val tags: List<String> = emptyList()) {

    /** Games that match what is typed. Empty when it is already the exact name of a game. */
    fun suggestions(typed: String): List<String> {
        val name = cleanName(typed)
        val names = games.map { it.name }
        return if (name in names) emptyList() else names.filter { it.contains(name, ignoreCase = true) }.take(6)
    }

    /** Tags without the numbered DLC tags, such as "DLC 1 - any%", that Windows used before it had the names. */
    val generalTags get() = tags.filterNot(NUMBERED_DLC::matches)

    /** Two tags for each DLC of this game, which the Report page of the Windows app reads. */
    fun dlcTags(game: String): List<String> =
        games.find { it.name == cleanName(game) }?.dlcs.orEmpty().flatMap { dlc ->
            listOf("any%", "100%").map { "${cleanName(dlc)} - $it" }
        }

    /** The tags to keep when another game than [game] is chosen. */
    fun withoutDlcTags(tags: String, game: String) =
        splitTags(tags).filterNot { it in dlcTags(game) || NUMBERED_DLC.matches(it) }.joinToString(", ")

    private companion object {
        val NUMBERED_DLC = Regex("DLC \\d+ - (any%|100%)", RegexOption.IGNORE_CASE)
    }
}

data class LibraryGame(val name: String = "", val dlcs: List<String> = emptyList())

fun splitTags(tags: String) = tags.split(",").map(::cleanName).filter(String::isNotEmpty)

fun toggleTag(tags: String, tag: String): String {
    val list = splitTags(tags)
    return cleanTags((if (tag in list) list - tag else list + tag).joinToString(","))
}
