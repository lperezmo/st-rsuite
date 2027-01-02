"""``set_value`` replaces the value of a keyed component from Python."""

from __future__ import annotations

import datetime as dt
from typing import Any

import pytest
import streamlit as st
from registration_stub import stubbed_registration

from st_rsuite import _set_value
from st_rsuite._set_value import set_value, settable, with_set_value

ITEMS = [{"label": name, "value": name} for name in "ab"]


@pytest.fixture
def state(monkeypatch):
    values: dict[str, Any] = {}
    monkeypatch.setattr(st, "session_state", values)
    return values


@pytest.fixture
def load(state):
    stubs = []

    def _load(widget: str):
        calls: list[dict[str, Any]] = []

        def register(_name: str, **_kwargs: Any):
            def render(**kwargs: Any):
                calls.append(kwargs)
                key = kwargs.get("key")
                if key is None:
                    return kwargs["default"]
                return state.setdefault(str(key), dict(kwargs["default"]))

            return with_set_value(render)

        stub = stubbed_registration(widget, register)
        module = stub.__enter__()
        stubs.append(stub)
        return getattr(module, widget), calls

    yield _load
    for stub in reversed(stubs):
        stub.__exit__(None, None, None)


@pytest.mark.parametrize(
    ("widget", "kwargs", "value", "expected", "sent"),
    [
        ("select_picker", {"items": ITEMS, "value": "a"}, "b", "b", {"value": "b"}),
        (
            "tag_picker",
            {"items": ITEMS, "value": ["a"]},
            ["b"],
            ["b"],
            {"value": ["b"]},
        ),
        ("radio_tile", {"options": ITEMS, "value": "a"}, "b", "b", {"value": "b"}),
        ("pin_input", {"value": "111111"}, "222222", "222222", {"value": "222222"}),
        ("carousel", {"items": [{}, {}]}, 1, 1, {"activeIndex": 1}),
        (
            "date_picker",
            {"value": dt.date(2026, 1, 5)},
            dt.date(2026, 3, 9),
            dt.date(2026, 3, 9),
            {"value": "2026-03-09"},
        ),
        (
            "time_picker",
            {"value": dt.time(9, 30)},
            dt.time(14, 45),
            dt.time(14, 45),
            {"value": "14:45:00"},
        ),
        (
            "date_range_picker",
            {"value": (dt.date(2026, 1, 5), dt.date(2026, 1, 9))},
            (dt.date(2026, 3, 9), dt.date(2026, 3, 12)),
            (dt.date(2026, 3, 9), dt.date(2026, 3, 12)),
            {"startValue": "2026-03-09", "endValue": "2026-03-12"},
        ),
    ],
)
def test_replaces_what_the_user_selected(
    state, load, widget, kwargs, value, expected, sent
):
    render, calls = load(widget)
    first = render(key="c", **kwargs)
    set_value("c", value)
    assert render(key="c", **kwargs) == expected != first
    assert calls[-1]["data"]["setValue"]["data"] == sent
    # What value= gives stays as it is, so the browser can tell the two apart.
    assert {name: calls[-1]["data"][name] for name in sent} == {
        name: calls[0]["data"][name] for name in sent
    }


def _browser(state, value, seen=None):
    """What the browser sends with a rerun: its value, and the last set it showed."""
    state["c"] = {"selected_date": value, **({"set_value_id": seen} if seen else {})}


def test_holds_until_the_browser_shows_it_then_the_user_decides(state, load):
    render, calls = load("date_picker")
    kwargs = {"value": dt.date(2026, 1, 5)}
    render(key="c", **kwargs)
    set_value("c", dt.date(2026, 3, 9))
    for _ in range(3):
        # Still the user's old value: a closed popover, or a click made too soon.
        _browser(state, "2026-02-02")
        assert render(key="c", **kwargs) == dt.date(2026, 3, 9)
        assert calls[-1]["data"]["setValue"]["confirmed"] is False
    seen = calls[-1]["data"]["setValue"]["id"]
    _browser(state, "2026-03-09", seen)
    assert render(key="c", **kwargs) == dt.date(2026, 3, 9)
    assert calls[-1]["data"]["setValue"]["confirmed"] is True
    _browser(state, "2026-02-02", seen)
    assert render(key="c", **kwargs) == dt.date(2026, 2, 2)


def test_the_same_value_in_every_run_needs_one_confirmation(state, load):
    render, calls = load("date_picker")
    ids, shows = [], []
    for run in range(5):
        set_value("c", dt.date(2026, 3, 9))
        assert render(key="c", value=dt.date(2026, 1, 5)) == dt.date(2026, 3, 9)
        request = calls[-1]["data"]["setValue"]
        ids.append(request["id"])
        shows.append(request["show"])
        if run == 3:
            _browser(state, "2026-02-02", request["id"])  # the user picks another one
        else:
            _browser(state, "2026-03-09", request["id"])
    assert len(set(ids[:4])) == 1
    assert ids[4] != ids[3]
    assert len(set(shows)) == 5


def test_on_change_is_for_the_user_only(state, load):
    render, calls = load("date_picker")
    changes = []
    kwargs = {
        "value": dt.date(2026, 1, 5),
        "key": "c",
        "on_change": lambda: changes.append(1),
    }
    render(**kwargs)

    def report():
        next(
            call
            for name, call in calls[-1].items()
            if name == "on_selected_date_change"
        )()

    report()
    assert changes == [1]
    set_value("c", dt.date(2026, 3, 9))
    render(**kwargs)
    seen = calls[-1]["data"]["setValue"]["id"]
    _browser(state, "2026-02-02")
    report()  # sent before the browser had the new value
    _browser(state, "2026-03-09", seen)
    report()  # the confirmation
    assert changes == [1]
    render(**kwargs)
    _browser(state, "2026-02-02", seen)
    report()
    assert changes == [1, 1]


def test_other_components_are_left_alone(state, load):
    render, calls = load("date_picker")
    set_value("other", dt.date(2026, 3, 9))
    render(key="c", value=dt.date(2026, 1, 5))
    render(value=dt.date(2026, 1, 5))
    assert all("setValue" not in call["data"] for call in calls)


def test_a_refused_value_changes_nothing_and_is_refused_once(state, load):
    render, calls = load("date_range_picker")
    first = render(key="c", value=(dt.date(2026, 1, 5), None))
    set_value("c", 5)
    with pytest.raises((TypeError, ValueError)):
        render(key="c", value=(dt.date(2026, 1, 5), None))
    assert render(key="c", value=(dt.date(2026, 1, 5), None)) == first
    assert "setValue" not in calls[-1]["data"]


def test_a_component_without_its_state_starts_over(state, load):
    render, calls = load("date_picker")
    set_value("c", dt.date(2026, 3, 9))
    render(key="c", value=dt.date(2026, 1, 5))
    del state["c"]
    render(key="c", value=dt.date(2026, 1, 5))
    assert "setValue" not in calls[-1]["data"]


def test_the_app_can_change_its_list_afterwards(state, load):
    render, _ = load("tag_picker")
    value = ["b"]
    set_value("c", value)
    value.append("a")
    assert render(key="c", items=ITEMS) == ["b"]


def test_components_without_a_value_say_so(state, load):
    render, _ = load("timeline")
    set_value("c", "a")
    with pytest.raises(ValueError, match="does not support"):
        render(items=[{"content": "a"}], key="c")


@pytest.mark.parametrize("key", [None, True, 1.5])
def test_needs_a_key(state, key):
    with pytest.raises(TypeError, match="key"):
        set_value(key, 1)


@pytest.fixture
def limited(state):
    """A component with a limit. None of st-rsuite's own refuses a value because
    of its other settings, but ``settable`` has to handle one that does."""
    calls: list[dict[str, Any]] = []

    @with_set_value
    def component(**kwargs: Any):
        calls.append(kwargs)
        return state.setdefault(kwargs["key"], dict(kwargs["default"]))

    def valid(value: int, max_value: int) -> bool:
        return value <= max_value

    @settable("value")
    def render(*, key: str, value: int, max_value: int = 100, on_change=None):
        if not valid(value, max_value):
            raise ValueError("value must not exceed max_value")
        result = component(
            key=key,
            default={"selected_value": value},
            data={"value": value, "maxValue": max_value},
            on_selected_value_change=on_change or (lambda: None),
        )
        selected = result["selected_value"]
        return selected if valid(selected, max_value) else value

    return render, calls


def _pick(state, value, seen):
    state["c"] = {"selected_value": value, "set_value_id": seen}


def _remount(state, call):
    """The browser mounts the component and confirms what it was last sent."""
    request = call["data"]["setValue"]
    if not request["confirmed"]:
        state["c"] = {**request["state"], "set_value_id": request["id"]}


def test_a_value_refused_before_it_was_confirmed_does_not_come_back(state, limited):
    render, calls = limited
    changes = []
    kwargs = {"key": "c", "value": 10, "on_change": lambda: changes.append(1)}
    set_value("c", 80)
    assert render(**kwargs) == 80
    first = calls[-1]
    assert render(max_value=50, **kwargs) == 10
    request = calls[-1]["data"]["setValue"]
    assert request["state"] == {"selected_value": 10}
    assert request["data"] == {"value": 10}
    # The confirmation of the refused value was on its way.
    _remount(state, first)
    calls[-1]["on_selected_value_change"]()
    assert render(max_value=50, **kwargs) == 10
    assert calls[-1]["data"]["setValue"] == request
    _remount(state, calls[-1])
    calls[-1]["on_selected_value_change"]()
    assert state["c"]["selected_value"] == 10
    assert render(max_value=50, **kwargs) == 10
    assert calls[-1]["data"]["setValue"]["confirmed"] is True
    assert render(**kwargs) == 10
    assert changes == []
    _pick(state, 30, request["id"])
    calls[-1]["on_selected_value_change"]()
    assert render(**kwargs) == 30
    assert changes == [1]


@pytest.mark.parametrize("runs_before", [0, 1])
def test_a_confirmed_value_that_is_refused_does_not_come_back(
    state, limited, runs_before
):
    render, calls = limited
    changes = []
    kwargs = {"key": "c", "value": 10, "on_change": lambda: changes.append(1)}
    set_value("c", 80)
    render(**kwargs)
    # Arrives with the run that also lowers the limit, or before it.
    _remount(state, calls[-1])
    for _ in range(runs_before):
        assert render(**kwargs) == 80
    assert render(max_value=50, **kwargs) == 10
    request = calls[-1]["data"]["setValue"]
    assert request["confirmed"] is False
    assert request["data"] == {"value": 10}
    # The browser has not confirmed it yet, and still has the refused value.
    _remount(state, calls[0])
    assert render(**kwargs) == 10
    _remount(state, calls[-1])
    calls[-1]["on_selected_value_change"]()
    assert render(**kwargs) == 10
    assert changes == []
    # It may also take over from a value= that took over.
    assert render(key="c", value=3, max_value=5) == 3
    _remount(state, calls[-1])
    assert render(key="c", value=3) == 3


def test_what_the_user_selected_stays_when_the_set_value_is_refused(state, limited):
    render, calls = limited
    set_value("c", 80)
    render(key="c", value=10)
    sent = calls[-1]["data"]["setValue"]
    _pick(state, 30, sent["id"])
    assert render(key="c", value=10, max_value=50) == 30
    request = calls[-1]["data"]["setValue"]
    # The same request, so the browser leaves what is on screen alone.
    assert (request["id"], request["show"]) == (sent["id"], sent["show"])
    assert (request["confirmed"], request["data"]) == (True, None)
    assert state["c"] == {"selected_value": 30, "set_value_id": sent["id"]}
    assert render(key="c", value=10) == 30


def test_a_set_value_survives_an_error_that_is_not_about_it(state, load):
    render, calls = load("carousel")
    slides = [{"content": name} for name in "abc"]
    set_value("c", 2)
    render(slides, key="c")
    _remount(state, calls[-1])
    assert render(slides, key="c") == 2
    with pytest.raises(TypeError):
        render([*slides, {"src": 5}], key="c")
    assert render(slides, key="c") == 2
    assert calls[-1]["data"]["setValue"]["data"] == {"activeIndex": 2}


def test_a_value_refused_in_the_run_that_confirms_it_does_not_come_back(state, limited):
    render, calls = limited
    set_value("c", 80)
    for limit in (100, 50, 49):
        assert render(key="c", value=min(limit, 60), max_value=limit) == min(80, limit)
        _remount(state, calls[-1])
    assert render(key="c", value=49) == 49


def test_a_value_refused_time_after_time_does_not_come_back(state, limited):
    render, calls = limited
    set_value("c", 80)
    for limit in (80, 70, 60, 50, 40, 30, 20, 10):
        render(key="c", value=limit, max_value=limit)
        _remount(state, calls[-1])
        assert render(key="c", value=limit, max_value=limit) == limit
    assert render(key="c", value=10) == 10


def test_a_value_refused_time_after_time_out_of_sight_does_not_come_back(
    state, limited
):
    render, calls = limited
    set_value("c", 80)
    render(key="c", value=10)
    render(key="c", value=45, max_value=50)
    late = calls[-1]
    render(key="c", value=40, max_value=42)
    _remount(state, late)
    for limit in range(35, 10, -3):
        assert render(key="c", value=limit, max_value=limit) == limit
    _remount(state, calls[-1])
    assert render(key="c", value=limit) == limit


def test_setting_and_refusing_a_value_by_turns_ends(state, limited):
    render, calls = limited
    for number in range(100):
        if number % 2 == 0:
            set_value("c", 80)
        render(key="c", value=10, max_value=50 if number % 2 else 100)
        request = calls[-1]["data"]["setValue"]
        if request["confirmed"]:
            break
        # Each confirmation brings about the next run.
        _remount(state, calls[-1])
    assert number < 20


def test_components_do_not_keep_each_other_running(state, limited):
    """Limits that move in every run, and refuse a value in every other one."""
    render, calls = limited
    set_value("a", 90)
    set_value("b", 90)
    for number in range(100):
        before = len(calls)
        for key, limit in (("a", 90 - number // 2), ("b", 91 - (number + 1) // 2)):
            render(key=key, value=limit, max_value=limit)
        requests = [
            (call["key"], call["data"]["setValue"])
            for call in calls[before:]
            if not call["data"]["setValue"]["confirmed"]
        ]
        if number > 2 and not requests:
            break
        # Each confirmation brings about the next run.
        for key, request in requests:
            state[key] = {**request["state"], "set_value_id": request["id"]}
    assert number < 20


def test_the_value_it_gave_way_to_can_be_refused_too(state, limited):
    render, calls = limited
    set_value("c", 80)
    render(key="c", value=40)
    assert render(key="c", value=40, max_value=50) == 40
    assert render(key="c", value=10, max_value=20) == 10
    assert calls[-1]["data"]["setValue"]["state"] == {"selected_value": 10}


def test_value_counts_from_when_it_took_over_until_it_is_confirmed(state, limited):
    render, calls = limited
    changes = []
    kwargs = {"key": "c", "on_change": lambda: changes.append(1)}
    set_value("c", 80)
    render(value=10, **kwargs)
    assert render(value=25, max_value=50, **kwargs) == 25
    late = calls[-1]
    assert render(value=25, max_value=50, **kwargs) == 25
    assert calls[-1]["data"]["setValue"] == late["data"]["setValue"]
    assert render(value=40, max_value=80, **kwargs) == 40
    assert render(value=30, max_value=60, **kwargs) == 30
    _remount(state, late)
    calls[-1]["on_selected_value_change"]()
    assert render(value=30, max_value=60, **kwargs) == 30
    _remount(state, calls[-1])
    calls[-1]["on_selected_value_change"]()
    # Confirmed: now value= is only where the component started, as always.
    assert render(value=20, max_value=60, **kwargs) == 30
    assert changes == []


@pytest.mark.parametrize("limits_move", [False, True])
def test_value_changing_in_every_run_settles(state, limited, limits_move):
    render, calls = limited
    changes = []

    def run(number):
        # The limit falls below the last value= in every run, or stays.
        limits = {"max_value": 50 - number if limits_move else 50}
        return render(
            key="c",
            value=50 - number,
            on_change=lambda: changes.append(1),
            **limits,
        )

    set_value("c", 80)
    render(key="c", value=10)
    run(0)
    run(1)
    # Every confirmation arrives one run late, and brings about the next run.
    confirmed = []
    for number in range(2, 12):
        call = calls[-2]
        request = call["data"]["setValue"]
        if not request["confirmed"] and request["id"] not in confirmed:
            confirmed.append(request["id"])
            before = state["c"]["selected_value"]
            _remount(state, call)
            if state["c"]["selected_value"] != before:
                calls[-1]["on_selected_value_change"]()
        run(number)
    assert len(confirmed) <= _set_value._MOST_TURNS + 2
    if limits_move:
        # Without its data, a new request has the browser show value=.
        last = [call["data"]["setValue"] for call in calls]
        dropped = next(n for n, sent in enumerate(last) if sent["data"] is None)
        assert last[dropped]["show"] != last[dropped - 1]["show"]
    assert calls[-1]["data"]["setValue"]["confirmed"] is True
    assert changes == []
    _pick(state, 5, calls[-1]["data"]["setValue"]["id"])
    calls[-1]["on_selected_value_change"]()
    assert run(12) == 5
    assert changes == [1]


def _refused_before_its_confirmation(state, render, calls, changes):
    """Three values= in a row, the last refused after the first was confirmed."""
    kwargs = {"key": "c", "on_change": lambda: changes.append(1)}
    set_value("c", 80)
    render(value=10, **kwargs)
    sent = []
    for value in (30, 25, 20):
        render(value=value, max_value=50, **kwargs)
        sent.append(calls[-1])
    _remount(state, sent[0])
    calls[-1]["on_selected_value_change"]()
    assert render(value=10, max_value=15, **kwargs) == 10
    return sent, kwargs


def test_late_confirmations_are_not_the_user(state, limited):
    render, calls = limited
    changes = []
    sent, kwargs = _refused_before_its_confirmation(state, render, calls, changes)
    for call in [*sent[1:], calls[-1]]:
        _remount(state, call)
        calls[-1]["on_selected_value_change"]()
        render(value=10, max_value=15, **kwargs)
    assert changes == []
    # Nor do they bring their values back.
    assert render(value=10, **kwargs) == 10
    _pick(state, 5, calls[-1]["data"]["setValue"]["id"])
    calls[-1]["on_selected_value_change"]()
    assert render(value=10, max_value=15, **kwargs) == 5
    assert changes == [1]


def test_setting_a_refused_value_again_waits_for_the_browser(state, limited):
    render, calls = limited
    changes = []
    sent, kwargs = _refused_before_its_confirmation(state, render, calls, changes)
    set_value("c", 20)
    assert render(value=10, **kwargs) == 20
    assert calls[-1]["data"]["setValue"]["confirmed"] is False
    _remount(state, sent[1])
    calls[-1]["on_selected_value_change"]()
    assert render(value=10, **kwargs) == 20
    assert changes == []


def test_a_change_back_to_the_set_value_is_still_the_user(state, load):
    render, calls = load("date_picker")
    changes = []
    set_value("c", dt.date(2026, 3, 9))
    render(key="c", on_change=lambda: changes.append(1), value=dt.date(2026, 1, 5))
    seen = calls[-1]["data"]["setValue"]["id"]
    for value in ("2026-03-09", "2026-02-02", "2026-03-09"):
        _browser(state, value, seen)
        calls[-1]["on_selected_date_change"]()
    assert changes == [1, 1]


def test_a_rerun_during_the_check_does_not_lose_the_value(state, load, monkeypatch):
    class Rerun(BaseException):
        pass

    def stop(*_args):
        raise Rerun

    render, _ = load("date_picker")
    set_value("c", dt.date(2026, 3, 9))
    with monkeypatch.context() as patch:
        patch.setattr(_set_value, "_check", stop)
        with pytest.raises(Rerun):
            render(key="c", value=dt.date(2026, 1, 5))
    assert render(key="c", value=dt.date(2026, 1, 5)) == dt.date(2026, 3, 9)


def test_a_number_as_key(state, load):
    render, _ = load("date_picker")
    set_value(7, dt.date(2026, 3, 9))
    assert render(key=7, value=dt.date(2026, 1, 5)) == dt.date(2026, 3, 9)
