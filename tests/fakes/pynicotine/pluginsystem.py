"""The part of pynicotine.pluginsystem that the plugin uses.

Nicotine+ assigns core and config to the BasePlugin class before it loads any plugin;
the tests assign fakes. A plugin declares its own commands, settings, and metasettings.
"""

from typing import ClassVar, Protocol


class Search(Protocol):
    def do_search(
        self, search_term: str, mode: str, *, switch_page: bool = True
    ) -> None: ...


class Users(Protocol):
    @property
    def login_status(self) -> int: ...


class Core(Protocol):
    @property
    def search(self) -> Search: ...

    @property
    def users(self) -> Users: ...


class Config(Protocol):
    def write_configuration(self) -> None: ...


class BasePlugin:
    core: ClassVar[Core]
    config: ClassVar[Config]

    def __init__(self) -> None:
        self.outputs: list[str] = []
        self.logs: list[str] = []

    def disable(self) -> None:
        pass

    def log(self, msg: str, msg_args: tuple[object, ...] | None = None) -> None:
        self.logs.append(msg % msg_args if msg_args is not None else msg)

    def output(self, text: str) -> None:
        self.outputs.append(text)
