"""Hours to beat from one HowLongToBeat game page, read only when the user asks for it.

The site searches by name through /api, which its robots.txt closes to scripts, so the user gives the game's link.
"""
import json
import re
import urllib.error
import urllib.request


def game_id(link):
    match = re.search(r"howlongtobeat\.com/game/(\d+)", link)
    return match and match[1]


def parse_page(page):
    """(name, [main, extra, full]) in hours, cut to half hours like the site does; None for a missing time."""
    data = json.loads(re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', page, re.DOTALL)[1])
    game = data["props"]["pageProps"]["game"]["data"]["game"][0]
    return game["game_name"], [game[key] // 1800 / 2 or None for key in ("comp_main", "comp_plus", "comp_100")]


def fetch(number):
    """The result of parse_page, or a text that says what went wrong. Blocks for up to 10 seconds."""
    request = urllib.request.Request(f"https://howlongtobeat.com/game/{number}",
                                     headers={"User-Agent": "GameTimeManager/2.0"})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return parse_page(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        return "HowLongToBeat does not know this game." if error.code == 404 else \
            f"HowLongToBeat refused the request ({error.code}). Type the hours in yourself."
    except OSError:
        return "HowLongToBeat did not answer. Check your connection and try again."
    except (KeyError, IndexError, TypeError, ValueError):
        return "The HowLongToBeat page has changed. Type the hours in yourself."
