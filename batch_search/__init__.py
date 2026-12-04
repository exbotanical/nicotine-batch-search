"""Adds /batch, which starts one global search per non-empty line of a list file.

Each line, without its surrounding whitespace, is the search term as written. A run
sends at most the configured number of searches, spaced apart, and records each term it
searches in the plugin settings, so the next run continues with the terms not yet
searched. Each search opens a search tab without switching to it.
"""

from pathlib import Path
from typing import TypedDict, override

from pynicotine.events import events
from pynicotine.pluginsystem import BasePlugin
from pynicotine.slskmessages import UserStatus


class Settings(TypedDict):
    list_file: str
    searches_per_run: int
    spacing_seconds: int
    # Not shown in Preferences, whose OK button would restore the list it showed
    searched: list[str]


def search_terms(lines: list[str]) -> list[str]:
    """Return each non-empty line without its surrounding whitespace.

    The terms are in file order and without duplicates.
    """
    return list(dict.fromkeys(term for line in lines if (term := line.strip())))


class Plugin(BasePlugin):
    def __init__(self) -> None:
        super().__init__()

        self.settings: Settings = {
            "list_file": "",
            "searches_per_run": 20,
            "spacing_seconds": 15,
            "searched": [],
        }
        self.metasettings: dict[str, dict[str, object]] = {
            "list_file": {
                "description": "List file, one search term per line:",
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
        }
        self.commands: dict[str, dict[str, object]] = {
            "batch": {
                "callback": self.batch_command,
                "description": (
                    "Search the next unsearched terms of the list file; stop "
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
                "No list file is set; choose one under Preferences > Plugins > "
                "Batch Search > Settings"
            )
            self.output(message)
            return False

        try:
            pending = self.unsearched_terms(list_file)
        except (OSError, UnicodeDecodeError) as error:
            self.output(f"Cannot read the list file: {error}")
            return False

        if not pending:
            self.output(
                f"Every term in {list_file} was searched; /batch reset starts over"
            )
            return True

        self.queue = pending[: self.settings["searches_per_run"]]
        message = (
            f"Searching {len(self.queue)} of {len(pending)} unsearched terms at "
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

        term = self.queue.pop(0)
        self.core.search.do_search(term, "global", switch_page=False)
        self.settings["searched"].append(term)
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

    def unsearched_terms(self, list_file: str) -> list[str]:
        with Path(list_file).open(encoding="utf-8") as handle:
            lines = handle.readlines()

        searched = set(self.settings["searched"])
        return [term for term in search_terms(lines) if term not in searched]
