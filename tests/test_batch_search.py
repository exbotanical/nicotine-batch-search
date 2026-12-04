from pathlib import Path

import pytest

from batch_search import Plugin, search_terms
from pynicotine.events import events
from pynicotine.slskmessages import UserStatus
from tests.conftest import Config, Core, write_list

TERMS = (
    "Zach Phillips Feed a Pigeon, Breed a Rat 2022",
    "",
    "  Plain Album 1999  ",
    "- [ ] Checkbox Album 2010",
)
FIRST = "Zach Phillips Feed a Pigeon, Breed a Rat 2022"
SECOND = "Plain Album 1999"
THIRD = "- [ ] Checkbox Album 2010"


@pytest.mark.parametrize(
    ("lines", "expected"),
    [
        (["Artist Album 2022\n"], ["Artist Album 2022"]),
        (["", "   ", "\n"], []),
        (["  Indented Album  \n"], ["Indented Album"]),
        (["- [ ] Artist Album", "- [x] Done"], ["- [ ] Artist Album", "- [x] Done"]),
        (["Same Album", "  Same Album", "Other"], ["Same Album", "Other"]),
        (["Same album", "Same Album"], ["Same album", "Same Album"]),
    ],
)
def test_search_terms(lines: list[str], expected: list[str]) -> None:
    assert search_terms(lines) == expected


def test_run_spaces_global_searches_without_switching_tabs(
    plugin: Plugin, core: Core
) -> None:
    write_list(plugin, *TERMS)

    assert plugin.batch_command("")
    events.advance(60)

    assert core.search.sent == [
        (0.0, FIRST, "global", False),
        (15.0, SECOND, "global", False),
        (30.0, THIRD, "global", False),
    ]


def test_run_stops_at_the_limit_and_the_next_run_continues(
    plugin: Plugin, core: Core
) -> None:
    write_list(plugin, *TERMS)
    plugin.settings["searches_per_run"] = 2

    assert plugin.batch_command("")
    events.advance(60)
    first_run = list(core.search.terms)
    assert plugin.batch_command("")
    events.advance(60)

    assert first_run == [FIRST, SECOND]
    assert core.search.terms[2:] == [THIRD]


def test_run_during_a_run_is_refused(plugin: Plugin, core: Core) -> None:
    write_list(plugin, *TERMS)

    assert plugin.batch_command("")
    assert not plugin.batch_command("")
    events.advance(60)

    assert len(core.search.sent) == 3


def test_stop_cancels_the_queued_searches_and_leaves_them_unsearched(
    plugin: Plugin, core: Core
) -> None:
    write_list(plugin, *TERMS)

    assert plugin.batch_command("")
    assert plugin.batch_command("stop")
    events.advance(60)
    assert core.search.terms == [FIRST]

    assert plugin.batch_command("")
    events.advance(60)
    assert core.search.terms[1:] == [SECOND, THIRD]


def test_reset_searches_from_the_first_line_again(plugin: Plugin, core: Core) -> None:
    write_list(plugin, *TERMS)
    assert plugin.batch_command("")
    events.advance(60)

    assert plugin.batch_command("")
    events.advance(60)
    assert len(core.search.sent) == 3

    assert plugin.batch_command("reset")
    assert plugin.batch_command("")
    events.advance(60)
    assert core.search.terms[3:] == core.search.terms[:3]


def test_each_search_is_written_to_the_config(plugin: Plugin) -> None:
    write_list(plugin, *TERMS)
    config = plugin.config
    assert isinstance(config, Config)

    assert plugin.batch_command("")
    events.advance(15)

    assert config.written == [[FIRST], [FIRST, SECOND]]


def test_disconnect_stops_the_run_and_leaves_the_rest_unsearched(
    plugin: Plugin, core: Core
) -> None:
    write_list(plugin, *TERMS)

    assert plugin.batch_command("")
    core.users.login_status = UserStatus.OFFLINE
    events.advance(60)
    assert core.search.terms == [FIRST]

    core.users.login_status = UserStatus.ONLINE
    assert plugin.batch_command("")
    events.advance(60)
    assert core.search.terms[1:] == [SECOND, THIRD]


def test_disable_cancels_the_scheduled_search(plugin: Plugin, core: Core) -> None:
    write_list(plugin, *TERMS)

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
    _ = Path(plugin.settings["list_file"]).write_bytes(b"Caf\xe9 Album\n")

    assert not plugin.batch_command("")
    assert core.search.sent == []


def test_run_while_offline_is_refused(plugin: Plugin, core: Core) -> None:
    write_list(plugin, *TERMS)
    core.users.login_status = UserStatus.OFFLINE

    assert not plugin.batch_command("")
    assert core.search.sent == []


def test_run_with_only_blank_lines_sends_nothing(plugin: Plugin, core: Core) -> None:
    write_list(plugin, "", "   ")

    assert plugin.batch_command("")
    assert core.search.sent == []
