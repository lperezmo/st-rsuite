"""What a component tells the browser about the value it has in Python."""

from __future__ import annotations

import datetime as dt
from typing import Any

import pytest
import streamlit as st
from registration_stub import stubbed_registration
from streamlit.errors import StreamlitDuplicateElementKey

from st_rsuite import _current
from st_rsuite._set_value import set_value, with_set_value

ITEMS = [{"label": name, "value": name} for name in "ab"]
DAY = dt.date(2026, 3, 9)
TIME = dt.time(9, 30)


@pytest.fixture
def state(monkeypatch):
    values: dict[str, Any] = {}
    monkeypatch.setattr(st, "session_state", values)
    return values


@pytest.fixture
def load(state):
    stubs = []

    def _load(widget: str, taken: tuple[str, ...] = ()):
        calls: list[dict[str, Any]] = []

        def register(_name: str, **_kwargs: Any):
            def render(**kwargs: Any):
                key = kwargs.get("key")
                if key is not None and key in taken:
                    raise StreamlitDuplicateElementKey(key)
                calls.append(kwargs)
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
    ("widget", "kwargs"),
    [
        ("carousel", {"items": [{"content": "a"}] * 3, "active_index": 2}),
        ("cascader", {"data": ITEMS, "value": "a"}),
        ("check_picker", {"items": ITEMS, "value": ["a"]}),
        ("check_tree", {"data": ITEMS, "value": ["a"]}),
        ("check_tree_picker", {"data": ITEMS, "value": ["a"]}),
        ("date_input", {"value": DAY}),
        ("date_picker", {"value": DAY}),
        ("date_range_input", {"value": (DAY, DAY + dt.timedelta(1))}),
        ("date_range_picker", {"value": (DAY, DAY + dt.timedelta(1))}),
        ("multi_cascade_tree", {"data": ITEMS, "value": ["a"]}),
        ("pin_input", {"value": "1234"}),
        ("radio_tile", {"options": ITEMS, "value": "a"}),
        ("select_picker", {"items": ITEMS, "value": "a"}),
        ("tag_picker", {"items": ITEMS, "value": ["a"]}),
        ("time_picker", {"value": TIME}),
        ("time_range_picker", {"value": (TIME, dt.time(10))}),
        ("tree_picker", {"data": ITEMS, "value": "a"}),
    ],
)
@pytest.mark.parametrize("key", ["c", None])
def test_says_which_entry_carries_the_value(state, load, widget, kwargs, key):
    render, calls = load(widget)
    render(key=key, **kwargs)
    data = calls[-1]["data"]
    current = data["current"]
    assert current["state"] == calls[-1]["default"]
    # An entry of the state means the same as the entry of the data it goes with.
    carried = {name: data[entry] for name, entry in current["names"].items()}
    assert carried == current["state"]
    assert all(value is not None for value in carried.values())


def test_the_id_changes_with_the_state_only(state, load):
    render, calls = load("select_picker")
    sent = []

    def run(value="a"):
        render(ITEMS, value=value, key="c")
        sent.append(calls[-1]["data"]["current"])
        return sent[-1]

    first = run()
    assert run() == first
    assert run(value="b") == first
    state["c"] = {"selected_value": "b"}
    assert run()["state"] == {"selected_value": "b"}
    state["c"] = {"selected_value": None}
    assert run()["state"] == {"selected_value": None}
    state["c"] = {"selected_value": "a"}
    run()
    # The component was not in the last run, so Streamlit dropped its state.
    del state["c"]
    run()
    # Nothing selected before counts after this, also when the value is the same.
    set_value("c", "a")
    run()
    ids = [each["id"] for each in sent]
    assert ids[0] == ids[1] == ids[2]
    assert len(set(ids)) == len(ids) - 2


def test_a_component_without_a_key(state, load):
    render, calls = load("select_picker")
    render(ITEMS, value="a")
    key = calls[-1]["key"]
    state[key] = {"selected_value": "b"}
    assert render(ITEMS, value="a") == "b"
    assert calls[-1]["key"] == key
    assert calls[-1]["data"]["current"]["state"] == {"selected_value": "b"}
    # As without a key, it is another component when it is given something else.
    assert render(ITEMS, value="a", placeholder="new") == "a"
    assert calls[-1]["key"] != key


def test_two_of_the_same_without_a_key(state, load):
    render, calls = load("select_picker")
    render(ITEMS)
    render, calls = load("select_picker", taken=(calls[-1]["key"],))
    render(ITEMS)
    assert calls[-1].get("key") is None
    assert "current" not in calls[-1]["data"]
    with pytest.raises(StreamlitDuplicateElementKey):
        load("select_picker", taken=("c",))[0](ITEMS, key="c")


def test_components_that_are_gone_are_forgotten(state, load, monkeypatch):
    monkeypatch.setattr(_current, "_MOST_SENT", 3)
    render, calls = load("select_picker")
    for number in range(10):
        render(ITEMS, key=f"c{number}")
        if number:
            del state[f"c{number}"]
    assert "c0" in state[_current._SENT_KEY]
    assert len(state[_current._SENT_KEY]) <= 4
    first = calls[0]["data"]["current"]
    render(ITEMS, key="c0")
    assert calls[-1]["data"]["current"] == first
