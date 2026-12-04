from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from batch_search import Plugin, Settings
from pynicotine.events import events
from pynicotine.pluginsystem import BasePlugin
from pynicotine.slskmessages import UserStatus

if TYPE_CHECKING:
    from collections.abc import Iterator


@dataclass
class Search:
    """Records each search with the scheduler time at which the plugin sent it."""

    sent: list[tuple[float, str, str, bool]] = field(default_factory=list)

    def do_search(
        self, search_term: str, mode: str, *, switch_page: bool = True
    ) -> None:
        self.sent.append((events.now, search_term, mode, switch_page))

    @property
    def terms(self) -> list[str]:
        return [term for _time, term, _mode, _switch_page in self.sent]


@dataclass
class Users:
    login_status: int = UserStatus.ONLINE


@dataclass
class Core:
    search: Search = field(default_factory=Search)
    users: Users = field(default_factory=Users)


@dataclass
class Config:
    """Records the searched releases each time Nicotine+ would write its config."""

    plugin_settings: Settings
    written: list[list[str]] = field(default_factory=list)

    def write_configuration(self) -> None:
        self.written.append(list(self.plugin_settings["searched"]))


@pytest.fixture(autouse=True)
def scheduler() -> Iterator[None]:
    events.clear()
    yield
    events.clear()


@pytest.fixture
def core() -> Core:
    return Core()


@pytest.fixture
def plugin(core: Core, tmp_path: Path) -> Plugin:
    plugin = Plugin()
    plugin.settings["list_file"] = str(tmp_path / "albums.md")
    BasePlugin.core = core
    BasePlugin.config = Config(plugin.settings)
    return plugin


def write_list(plugin: Plugin, *lines: str) -> None:
    text = "\n".join(lines) + "\n"
    _ = Path(plugin.settings["list_file"]).write_text(text, encoding="utf-8")
