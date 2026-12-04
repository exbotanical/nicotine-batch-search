from pathlib import Path

import pytest

from batch_search import Plugin, releases, search_term
from pynicotine.events import events
from pynicotine.slskmessages import UserStatus
from tests.conftest import Config, Core, write_list

ALBUMS = (
    "- [ ] Zach Phillips Feed a Pigeon, Breed a Rat 2022",
    "- [x] Checked Artist Done Album 2001",
    "Plain Line Artist Plain Album 1999",
    "* [ ] Star Bullet Album 2010",
)


@pytest.mark.parametrize(
    ("lines", "expected"),
    [
        (["- [ ] Artist Album 2022"], ["Artist Album 2022"]),
        (["- [x] Artist Album 2022", "- [X] Other Album 2001"], []),
        (["", "   ", "\n"], []),
        (["Plain Artist Plain Album"], ["Plain Artist Plain Album"]),
        (["- [ ]", "- [ ]   "], []),
        (["* [ ] Star Album", "+ [ ] Plus Album"], ["Star Album", "Plus Album"]),
        (["  - [ ]  Indented Album 2000  \n"], ["Indented Album 2000"]),
        (["- [ ] Same Album", "Same Album", "- [ ] Other"], ["Same Album", "Other"]),
        (["- [x]Done", "- [ ]Undone"], ["Undone"]),
    ],
)
def test_releases(lines: list[str], expected: list[str]) -> None:
    assert releases(lines) == expected


@pytest.mark.parametrize(
    ("release", "keep_year", "expected"),
    [
        (
            "Zach Phillips Feed a Pigeon, Breed a Rat 2022",
            False,
            "Zach Phillips Feed a Pigeon, Breed a Rat",
        ),
        (
            "Zach Phillips Feed a Pigeon, Breed a Rat 2022",
            True,
            "Zach Phillips Feed a Pigeon, Breed a Rat 2022",
        ),
        ("Prince 1999 1982", False, "Prince 1999"),
        ("No Year Artist No Year Album", False, "No Year Artist No Year Album"),
        ("2022", False, "2022"),
        ("Artist 12345", False, "Artist 12345"),
        ("Artist 2022 Album", False, "Artist 2022 Album"),
    ],
)
def test_search_term(release: str, *, keep_year: bool, expected: str) -> None:
    assert search_term(release, keep_year=keep_year) == expected


def test_run_spaces_global_searches_without_switching_tabs(
    plugin: Plugin, core: Core
) -> None:
    write_list(plugin, *ALBUMS)

    assert plugin.batch_command("")
    events.advance(60)

    assert core.search.sent == [
        (0.0, "Zach Phillips Feed a Pigeon, Breed a Rat", "global", False),
        (15.0, "Plain Line Artist Plain Album", "global", False),
        (30.0, "Star Bullet Album", "global", False),
    ]


def test_run_stops_at_the_limit_and_the_next_run_continues(
    plugin: Plugin, core: Core
) -> None:
    write_list(plugin, *ALBUMS)
    plugin.settings["searches_per_run"] = 2

    assert plugin.batch_command("")
    events.advance(60)
    first_run = list(core.search.terms)
    assert plugin.batch_command("")
    events.advance(60)

    assert first_run == [
        "Zach Phillips Feed a Pigeon, Breed a Rat",
        "Plain Line Artist Plain Album",
    ]
    assert core.search.terms[2:] == ["Star Bullet Album"]


def test_run_during_a_run_is_refused(plugin: Plugin, core: Core) -> None:
    write_list(plugin, *ALBUMS)

    assert plugin.batch_command("")
    assert not plugin.batch_command("")
    events.advance(60)

    assert len(core.search.sent) == 3


def test_stop_cancels_the_queued_searches_and_leaves_them_unsearched(
    plugin: Plugin, core: Core
) -> None:
    write_list(plugin, *ALBUMS)

    assert plugin.batch_command("")
    assert plugin.batch_command("stop")
    events.advance(60)
    assert core.search.terms == ["Zach Phillips Feed a Pigeon, Breed a Rat"]

    assert plugin.batch_command("")
    events.advance(60)
    assert core.search.terms[1:] == [
        "Plain Line Artist Plain Album",
        "Star Bullet Album",
    ]


def test_reset_searches_from_the_first_line_again(plugin: Plugin, core: Core) -> None:
    write_list(plugin, *ALBUMS)
    assert plugin.batch_command("")
    events.advance(60)

    assert plugin.batch_command("")
    events.advance(60)
    assert len(core.search.sent) == 3

    assert plugin.batch_command("reset")
    assert plugin.batch_command("")
    events.advance(60)
    assert core.search.terms[3:] == core.search.terms[:3]


def test_keep_year_keeps_the_year_in_the_search_term(
    plugin: Plugin, core: Core
) -> None:
    write_list(plugin, "- [ ] Artist Album 2022")
    plugin.settings["keep_year"] = True

    assert plugin.batch_command("")

    assert core.search.terms == ["Artist Album 2022"]


def test_each_search_is_written_to_the_config(plugin: Plugin) -> None:
    write_list(plugin, *ALBUMS)
    config = plugin.config
    assert isinstance(config, Config)

    assert plugin.batch_command("")
    events.advance(15)

    assert config.written == [
        ["Zach Phillips Feed a Pigeon, Breed a Rat 2022"],
        [
            "Zach Phillips Feed a Pigeon, Breed a Rat 2022",
            "Plain Line Artist Plain Album 1999",
        ],
    ]


def test_disconnect_stops_the_run_and_leaves_the_rest_unsearched(
    plugin: Plugin, core: Core
) -> None:
    write_list(plugin, *ALBUMS)

    assert plugin.batch_command("")
    core.users.login_status = UserStatus.OFFLINE
    events.advance(60)
    assert core.search.terms == ["Zach Phillips Feed a Pigeon, Breed a Rat"]

    core.users.login_status = UserStatus.ONLINE
    assert plugin.batch_command("")
    events.advance(60)
    assert core.search.terms[1:] == [
        "Plain Line Artist Plain Album",
        "Star Bullet Album",
    ]


def test_disable_cancels_the_scheduled_search(plugin: Plugin, core: Core) -> None:
    write_list(plugin, *ALBUMS)

    assert plugin.batch_command("")
    plugin.disable()
    events.advance(60)

    assert len(core.search.sent) == 1


@pytest.mark.parametrize("list_file", ["", "missing.md"])
def test_run_without_a_readable_list_is_refused(
    plugin: Plugin, core: Core, tmp_path: Path, list_file: str
) -> None:
    plugin.settings["list_file"] = str(tmp_path / list_file) if list_file else ""

    assert not plugin.batch_command("")
    assert core.search.sent == []


def test_run_with_a_list_that_is_not_utf8_is_refused(
    plugin: Plugin, core: Core
) -> None:
    _ = Path(plugin.settings["list_file"]).write_bytes(b"- [ ] Caf\xe9 Album\n")

    assert not plugin.batch_command("")
    assert core.search.sent == []


def test_run_while_offline_is_refused(plugin: Plugin, core: Core) -> None:
    write_list(plugin, *ALBUMS)
    core.users.login_status = UserStatus.OFFLINE

    assert not plugin.batch_command("")
    assert core.search.sent == []


def test_run_with_every_release_searched_sends_nothing(
    plugin: Plugin, core: Core
) -> None:
    write_list(plugin, "- [x] Done Album 2001", "")

    assert plugin.batch_command("")
    assert core.search.sent == []
