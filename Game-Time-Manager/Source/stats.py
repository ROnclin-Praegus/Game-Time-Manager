"""Time parsing, filtering, totals and the timeline report. No database or window code."""
import re
from datetime import datetime

STAMP = "%d/%m/%Y %H:%M:%S"
# How sessions named a DLC before: by its place in the list instead of by its name
NUMBERED_DLC = re.compile(r"DLC (\d+) - (any%|100%)", re.IGNORECASE)


def parse_stamp(text):
    try:
        return datetime.strptime(text, STAMP)
    except (TypeError, ValueError):
        return None


def parse_seconds(text):
    """Seconds in 'HH:MM:SS.cc', or None when it is not a time."""
    match = re.fullmatch(r"(\d+):(\d{1,2}):(\d{1,2}(?:\.\d+)?)", (text or "").strip())
    return int(match[1]) * 3600 + int(match[2]) * 60 + float(match[3]) if match else None


def format_clock(seconds):
    hundredths = int(seconds * 100 + 1e-6)
    return f"{hundredths // 360000:02}:{hundredths // 6000 % 60:02}:{hundredths // 100 % 60:02}.{hundredths % 100:02}"


def format_short(seconds):
    seconds = int(seconds)
    return f"{seconds // 3600}h {seconds // 60 % 60}m {seconds % 60}s"


def parse_hours(text):
    """Hours as typed or copied from HowLongToBeat ('12', '12.5', '12,5', '12½'); None when empty."""
    text = re.sub(r"\s*(hours?|h)$", "", text.strip(), flags=re.IGNORECASE).replace(",", ".").replace("½", ".5")
    if not text:
        return None
    if not re.fullmatch(r"\d*\.?\d+", text):
        raise ValueError("Hours must be a number, such as 12.5.")
    return float(text)


def split_tags(tags):
    return [t.strip() for t in (tags or "").split(",") if t.strip()]


def dlc_tags(name):
    return [f"{name} - any%", f"{name} - 100%"]


def rename_dlc_tags(tags, old, new):
    names = dict(zip(dlc_tags(old), dlc_tags(new)))
    return ", ".join(names.get(tag, tag) for tag in split_tags(tags))


def filter_history(rows, start=None, end=None, game=None, tag=None):
    """Keep rows (id, game, tags, start, end, total) that match every given filter."""
    kept = []
    for row in rows:
        when = parse_stamp(row[3])
        if (when is None or (start and when < start) or (end and when > end)
                or (game and row[1] != game) or (tag and tag not in split_tags(row[2]))):
            continue
        kept.append(row)
    return kept


def total_seconds(rows):
    return sum(parse_seconds(row[5]) or 0 for row in rows)


def totals_by_game_and_tag(rows, only_tag=None):
    games, tags = {}, {}
    for _, game, tag_text, _, _, total in rows:
        seconds = parse_seconds(total) or 0
        if seconds <= 0:
            continue
        games[game or "Unknown"] = games.get(game or "Unknown", 0) + seconds
        for tag in split_tags(tag_text) or ["None"]:
            if only_tag is None or tag == only_tag:
                tags[tag] = tags.get(tag, 0) + seconds
    return games, tags


def build_report(game, rows, dlcs):
    """Timeline of one game from the tags 'Base game - any%', '<DLC name> - 100%' and so on."""
    sessions = []
    for row in rows:
        when = parse_stamp(row[3])
        if row[1] == game and when:
            sessions.append((when, split_tags(row[2]), parse_seconds(row[5]) or 0))
    sessions.sort(key=lambda s: s[0])
    dlcs = [d for d in dlcs if d and d.strip()]

    def clock(seconds):
        return format_clock(int(seconds))

    def section(title, prefix, is_base_game):
        any_tag, full_tag = dlc_tags(prefix)
        played = [when for when, tags, _ in sessions if any_tag in tags or full_tag in tags]
        full = [when for when, tags, _ in sessions if full_tag in tags]
        any_time = sum(sec for _, tags, sec in sessions if any_tag in tags)
        full_time = sum(sec for _, tags, sec in sessions if full_tag in tags)
        # A base game that was only played for 100% shows that time as its finish time
        finish_time = full_time if is_base_game and any_time <= 0 else any_time

        def day(dates, index):
            return dates[index].strftime("%d/%m/%Y") if dates else "empty"

        text = (f"{title}:\nStarted: {day(played, 0)}\n"
                f"Finished: {day(played, -1)} - time: {clock(finish_time)}\n"
                f"100%'d: {day(full, -1)} - time: {clock(full_time)}\n\n---\n\n")
        return text, any_time, full_time

    sections = [section("Base game", "Base game", True)]
    sections += [section(f"DLC {i} ({name})", name, False) for i, name in enumerate(dlcs, 1)]
    # Sessions of a DLC that is not in the list (any more) keep their place in the report
    matches = (re.fullmatch(r"(.+) - (any%|100%)", tag) for _, tags, _ in sessions for tag in tags)
    others = {match[1] for match in matches if match}
    for name in sorted(others - {"Base game", *dlcs}):
        numbered = NUMBERED_DLC.fullmatch(f"{name} - any%")
        sections.append(section(f"{name} ({name} - name missing)" if numbered else name, name, False))

    return (f"Timeline ({game}):\n\n" + "".join(s[0] for s in sections)
            + f"Total time:\nany%: {clock(sum(s[1] for s in sections))}\n100%: {clock(sum(s[2] for s in sections))}\n")
