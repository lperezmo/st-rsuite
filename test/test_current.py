"""What a component tells the browser about the value it has in Python."""

from __future__ import annotations

import datetime as dt
from typing import Any

import pytest
import streamlit as st
from registration_stub import stubbed_registration
from streamlit.elements.lib import form_utils
from streamlit.errors import StreamlitDuplicateElementId, StreamlitDuplicateElementKey

from st_rsuite import _current, _set_value
from st_rsuite._set_value import set_value, settable, with_set_value

ITEMS = [{"label": name, "value": name} for name in "ab"]
DAY = dt.date(2026, 3, 9)
TIME = dt.time(9, 30)


@pytest.fixture
def state(monkeypatch):
    values: dict[str, Any] = {}
    monkeypatch.setattr(st, "session_state", values)
    monkeypatch.setattr(_current, "_last_sent_back", {})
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


def _pick(state, call, value):
    """The browser sends what the user selected."""
    state[call["key"]] = {"selected_value": value}
    call["on_selected_value_change"]()


def test_nothing_new_is_sent_after_the_user_selected(state, load):
    render, calls = load("select_picker")
    render(ITEMS, value="a", key="c")
    for value in ("b", None, "a"):
        _pick(state, calls[-1], value)
        assert render(ITEMS, value="a", key="c") == value
        assert calls[-1]["data"] == calls[0]["data"]


def test_the_id_is_new_when_something_else_changes_the_value(state, load):
    render, calls = load("select_picker")
    seen = []

    def run(**kwargs):
        value = render(ITEMS, **{"value": "a", "key": "c", **kwargs})
        current = calls[-1]["data"]["current"]
        assert current["id"] not in seen
        assert current["state"] == {"selected_value": value}
        seen.append(current["id"])

    def undo():
        state["c"] = {"selected_value": "a"}

    run()
    # Streamlit dropped the state, since the component was not in the last run.
    del state["c"]
    run()
    _pick(state, calls[-1], "b")
    state["c"] = {"selected_value": None}
    run(on_change=undo)
    _pick(state, calls[-1], "b")
    run()
    # The same value as before, but what the user selected no longer counts.
    set_value("c", "a")
    run()


@pytest.mark.parametrize("how", ["clear", "del", "write"])
def test_what_the_browser_sends_again_is_not_a_new_pick(state, load, how):
    render, calls = load("select_picker")

    def run():
        value = render(ITEMS, value="a", key="c")
        return value, calls[-1]["data"]["current"]

    run()
    _pick(state, calls[-1], "b")
    run()
    if how == "clear":
        state.clear()
    elif how == "del":
        del state["c"]
    else:
        state["c"] = {"selected_value": "a"}
    assert run()[0] == "a"
    # The browser still has it, under an id that is gone.
    _pick(state, calls[-1], "b")
    value, current = run()
    assert (value, current["state"]) == ("b", {"selected_value": "b"})
    _pick(state, calls[-1], "a")
    value, after = run()
    assert (value, after) == ("a", current)


def test_a_set_value_the_browser_did_not_confirm_keeps_its_id(state, load):
    render, calls = load("select_picker")
    render(ITEMS, value="a", key="c")
    _pick(state, calls[-1], "b")
    render(ITEMS, value="a", key="c")
    set_value("c", "a")
    sent = []
    for _ in range(3):
        assert render(ITEMS, value="a", key="c") == "a"
        sent.append(calls[-1]["data"]["current"])
        # Unsent in a form, so the browser sends what it had.
        _pick(state, calls[-1], "b")
    assert sent[0] == sent[1] == sent[2]
    request = calls[-1]["data"]["setValue"]
    state["c"] = {"selected_value": "b", "set_value_id": request["id"]}
    calls[-1]["on_selected_value_change"]()
    assert render(ITEMS, value="a", key="c") == "b"


def _confirm(state, call):
    request = call["data"]["setValue"]
    state[call["key"]] = {**request["state"], "set_value_id": request["id"]}


def test_a_confirmed_set_value_sent_again_is_not_a_new_pick(state, load):
    render, calls = load("select_picker")
    set_value("c", "b")
    render(ITEMS, value="a", key="c")
    # Python has it already, so Streamlit runs no callback.
    _confirm(state, calls[-1])
    render(ITEMS, value="a", key="c")
    state.clear()
    assert render(ITEMS, value="a", key="c") == "a"
    _pick(state, calls[-1], "b")
    assert render(ITEMS, value="a", key="c") == "b"
    assert calls[-1]["data"]["current"]["state"] == {"selected_value": "b"}


def test_a_second_set_value_in_an_unsent_form_keeps_its_id(state, load):
    render, calls = load("select_picker")
    set_value("c", "b")
    render(ITEMS, value="a", key="c")
    _confirm(state, calls[-1])
    had = state["c"]
    render(ITEMS, value="a", key="c")
    set_value("c", "a")
    render(ITEMS, value="a", key="c")
    sent = calls[-1]["data"]["current"]
    for _ in range(2):
        state["c"] = had
        calls[-1]["on_selected_value_change"]()
        assert render(ITEMS, value="a", key="c") == "a"
        assert calls[-1]["data"]["current"] == sent


def test_what_the_browser_sent_last_is_kept_for_so_many(state, load, monkeypatch):
    monkeypatch.setattr(_current, "_MOST_SENT_BACK", 2)
    render, calls = load("select_picker")
    for key in ("c", "d", "e"):
        render(ITEMS, value="a", key=key)
        _pick(state, calls[-1], "b")
    assert [key for _, key in _current._last_sent_back] == ["d", "e"]


def test_a_range_the_app_undoes(state, load):
    render, calls = load("date_range_picker")
    first = {"start_date": "2026-03-09", "end_date": "2026-03-09"}

    def run():
        render(value=(DAY, DAY), key="c", on_change=lambda: state.update(c=first))
        return calls[-1]["data"]["current"]

    before = run()
    state["c"] = {"start_date": "2026-03-10", "end_date": "2026-03-11"}
    calls[-1]["on_start_date_change"]()
    calls[-1]["on_end_date_change"]()
    after = run()
    assert after["state"] == first
    assert after["id"] != before["id"]


def test_a_value_the_component_no_longer_takes_is_not_sent(state):
    calls = []

    @with_set_value
    def component(**kwargs: Any):
        calls.append(kwargs)
        return state.setdefault(kwargs["key"], dict(kwargs["default"]))

    @settable("value")
    def render(*, key: str, value: int, most: int):
        if value > most:
            raise ValueError("too much")
        return component(
            key=key,
            default={"selected_value": value},
            data={"value": value},
            on_selected_value_change=lambda: None,
        )

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(_set_value, "_MOST_TURNS", 0)
        set_value("c", 80)
        render(key="c", value=10, most=100)
        request = calls[-1]["data"]["setValue"]
        assert calls[-1]["data"]["current"]["state"] == {"selected_value": 80}
        state["c"] = {**request["state"], "set_value_id": request["id"]}
        render(key="c", value=10, most=50)
    data = calls[-1]["data"]
    assert data["setValue"]["data"] is None
    assert data["current"]["state"] == {}
    assert data["current"]["id"] != calls[0]["data"]["current"]["id"]


@pytest.mark.parametrize("only_place_counts", [True, False])
def test_a_component_without_a_key(state, load, monkeypatch, only_place_counts):
    monkeypatch.setattr(_current, "_ONLY_PLACE_COUNTS", only_place_counts)
    render, calls = load("select_picker")
    render(ITEMS, value="a")
    _pick(state, calls[-1], "b")
    assert render(ITEMS, value="a") == "b"
    assert calls[-1]["key"] == calls[0]["key"]
    # The same component only where Streamlit takes it for the same.
    same = render(ITEMS, value="a", placeholder="new") == "b"
    assert same is only_place_counts
    # Elsewhere on the page it is another one.
    with st.sidebar:
        assert render(ITEMS, value="a") == "a"
    with monkeypatch.context() as patch:
        # There are no forms outside a running app.
        patch.setattr(form_utils, "current_form_id", lambda _dg: "form")
        assert render(ITEMS, value="a") == "a"


def test_two_of_the_same_without_a_key(state, load):
    render, calls = load("select_picker")
    render(ITEMS)
    render, _ = load("select_picker", taken=(calls[-1]["key"],))
    with pytest.raises(StreamlitDuplicateElementId):
        render(ITEMS)
    with pytest.raises(StreamlitDuplicateElementKey):
        load("select_picker", taken=("c",))[0](ITEMS, key="c")


def test_without_a_place_there_is_no_key(state, load, monkeypatch):
    monkeypatch.setattr(st, "_main", None)
    render, calls = load("select_picker")
    assert render(ITEMS, value="a") == "a"
    assert calls[-1].get("key") is None
    assert "current" not in calls[-1]["data"]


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


def test_looking_for_components_that_are_gone_stays_rare(state, load, monkeypatch):
    monkeypatch.setattr(_current, "_MOST_SENT", 10)
    lookups = 0

    class Counting(dict):
        def __contains__(self, name):
            nonlocal lookups
            lookups += 1
            return super().__contains__(name)

    counting = Counting()
    monkeypatch.setattr(st, "session_state", counting)
    render, _ = load("select_picker")
    for number in range(200):
        render(ITEMS, key=f"c{number}")
        counting[f"c{number}"] = {"selected_value": None}
    assert len(counting[_current._SENT_KEY]) == 200
    # A few for each component, not one for each of the others every time.
    assert lookups < 200 * 10


def test_an_empty_key_works_where_streamlit_has_no_state_for_one(load, monkeypatch):
    class Refusing(dict):
        def _refuse(self, name):
            if name == "":
                raise ValueError("Invalid key")

        def get(self, name, default=None):
            self._refuse(name)
            return super().get(name, default)

        def __contains__(self, name):
            self._refuse(name)
            return super().__contains__(name)

    render, calls = load("select_picker")
    monkeypatch.setattr(st, "session_state", Refusing())
    assert render(ITEMS, value="a", key="") == "a"
    assert calls[-1]["key"] == ""
    assert "current" not in calls[-1]["data"]


def test_without_a_key_items_may_have_keys_of_several_types(state, load):
    render, calls = load("select_picker")
    items = [{"label": "a", "value": "a", 1: 2}]
    for _ in range(2):
        assert render(items, value="a") == "a"
    assert calls[0]["key"] == calls[1]["key"]


def test_a_changed_private_function_of_streamlit_means_no_key(state, load, monkeypatch):
    monkeypatch.setattr(form_utils, "current_form_id", lambda: "")
    render, calls = load("select_picker")
    assert render(ITEMS, value="a") == "a"
    assert calls[-1].get("key") is None
