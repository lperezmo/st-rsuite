"""``set_value`` replaces the value of a keyed component from Python."""

from __future__ import annotations

import datetime as dt
from typing import Any

import pytest
import streamlit as st
from registration_stub import stubbed_registration

from st_rsuite._set_value import set_value, with_set_value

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
                return state.setdefault(key, dict(kwargs["default"]))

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


def test_each_call_is_a_new_request_and_a_rerun_is_not(state, load):
    render, calls = load("date_picker")
    render(key="c", value=dt.date(2026, 1, 5))
    ids = []
    for _ in range(2):
        set_value("c", dt.date(2026, 3, 9))
        for _ in range(2):
            render(key="c", value=dt.date(2026, 1, 5))
            ids.append(calls[-1]["data"]["setValue"]["id"])
    assert ids[0] == ids[1] != ids[2] == ids[3]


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
