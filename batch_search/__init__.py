"""Adds /batch, which starts one global search per release line of a checklist file.

A release line is an unchecked item such as `- [ ] Artist Album 2022`, or any other
non-empty line; checked items (`- [x] ...`) are skipped. A run sends at most the
configured number of searches, spaced apart, and records each release it searches in the
plugin settings, so the next run continues with the releases not yet searched. Each
search opens a search tab without switching to it.
"""

import re
from pathlib import Path
from typing import TypedDict, override

from pynicotine.events import events
from pynicotine.pluginsystem import BasePlugin
from pynicotine.slskmessages import UserStatus

UNCHECKED_ITEM = re.compile(r"[-*+]\s+\[ \]\s*(?P<release>.*)")
CHECKED_ITEM = re.compile(r"[-*+]\s+\[[xX]\]")
TRAILING_YEAR = re.compile(r"\s+\d{4}$")


class Settings(TypedDict):
    list_file: str
    searches_per_run: int
    spacing_seconds: int
    keep_year: bool
    # Not shown in Preferences, whose OK button would restore the list it showed
    searched: list[str]


def releases(lines: list[str]) -> list[str]:
    """Return the release of each unchecked item and each other non-empty line.

    The releases are in file order and without duplicates.
    """
    found: dict[str, None] = {}
    for line in lines:
        text = line.strip()
        if CHECKED_ITEM.match(text):
            continue
        item = UNCHECKED_ITEM.match(text)
        release = item["release"].strip() if item else text
        if release:
            found[release] = None
    return list(found)


def search_term(release: str, *, keep_year: bool) -> str:
    """Return the release without its trailing four-digit year, unless keep_year is set.

    A Soulseek search matches only files whose paths contain every keyword, and album
    folder names often omit the year.
    """
    return release if keep_year else TRAILING_YEAR.sub("", release)


class Plugin(BasePlugin):
    def __init__(self) -> None:
        super().__init__()

        self.settings: Settings = {
            "list_file": "",
            "searches_per_run": 20,
            "spacing_seconds": 15,
            "keep_year": False,
            "searched": [],
        }
        self.metasettings: dict[str, dict[str, object]] = {
            "list_file": {
                "description": (
                    "Checklist file, one release per line (- [ ] artist album year):"
                ),
                "type": "file",
                "chooser": "file",
            },
            "searches_per_run": {
                "description": "Searches per /batch run:",
                "type": "int",
                "minimum": 1,
            },
            "spacing_seconds": {
                "description": "Seconds between searches:",
                "type": "int",
                "minimum": 1,
            },
            "keep_year": {
                "description": "Keep the trailing year in search terms",
                "type": "bool",
            },
        }
        self.commands: dict[str, dict[str, object]] = {
            "batch": {
                "callback": self.batch_command,
                "description": (
                    "Search the next unsearched releases of the checklist file; stop "
                    "cancels the queued searches, reset also forgets the searched ones"
                ),
                "parameters": ["[stop|reset]"],
            },
        }
        self.queue: list[str] = []
        self.event_id: int | None = None

    @override
    def disable(self) -> None:
        # The plugin handler cancels only scheduled events that the scheduler thread has
        # already registered, which misses a search scheduled in the last 0.2 seconds
        _ = self.stop_run()

    def batch_command(self, args: str, **_unused: object) -> bool:
        words = args.split()
        action = words[0] if words else None

        if action == "stop":
            self.output(f"Stopped; queued searches cancelled: {self.stop_run()}")
            return True

        if action == "reset":
            unsent = self.stop_run()
            self.settings["searched"].clear()
            self.config.write_configuration()
            message = (
                f"Reset; queued searches cancelled: {unsent}. The next /batch starts "
                "at the first line"
            )
            self.output(message)
            return True

        return self.start_run()

    def start_run(self) -> bool:
        if self.queue:
            self.output("A run is in progress; /batch stop cancels it")
            return False

        if self.core.users.login_status == UserStatus.OFFLINE:
            self.output("Not connected to the server")
            return False

        list_file = self.settings["list_file"]
        if not list_file:
            message = (
                "No checklist file is set; choose one under Preferences > Plugins > "
                "Batch Search > Settings"
            )
            self.output(message)
            return False

        try:
            pending = self.unsearched_releases(list_file)
        except (OSError, UnicodeDecodeError) as error:
            self.output(f"Cannot read the checklist file: {error}")
            return False

        if not pending:
            self.output(
                f"Every release in {list_file} was searched; /batch reset starts over"
            )
            return True

        self.queue = pending[: self.settings["searches_per_run"]]
        message = (
            f"Searching {len(self.queue)} of {len(pending)} unsearched releases at "
            f"{self.settings['spacing_seconds']}-second intervals"
        )
        self.output(message)
        self.search_next()
        return True

    def search_next(self) -> None:
        self.event_id = None

        if self.core.users.login_status == UserStatus.OFFLINE:
            self.log(
                "Stopped, not connected to the server; queued searches cancelled: %d",
                (len(self.queue),),
            )
            self.queue.clear()
            return

        release = self.queue.pop(0)
        term = search_term(release, keep_year=self.settings["keep_year"])
        self.core.search.do_search(term, "global", switch_page=False)
        self.settings["searched"].append(release)
        self.config.write_configuration()
        self.log(
            'Searched "%s"; searches left in this run: %d', (term, len(self.queue))
        )

        if self.queue:
            self.event_id = events.schedule(
                delay=self.settings["spacing_seconds"], callback=self.search_next
            )

    def stop_run(self) -> int:
        """Cancel the queued searches and return their count."""
        if self.event_id is not None:
            events.cancel_scheduled(self.event_id)
            self.event_id = None

        unsent = len(self.queue)
        self.queue.clear()
        return unsent

    def unsearched_releases(self, list_file: str) -> list[str]:
        with Path(list_file).open(encoding="utf-8") as handle:
            lines = handle.readlines()

        searched = set(self.settings["searched"])
        return [release for release in releases(lines) if release not in searched]
