"""Streamlit fixture app for the remount e2e test: one component, mounted in the
way the URL names."""

import datetime as dt

import streamlit as st

import st_rsuite

ITEMS = [{"label": name, "value": name} for name in ("one", "two", "three")]
DAY = dt.date(2026, 3, 9)
COMPONENTS = {
    "carousel": {
        "items": [{"content": name} for name in ("one", "two", "three")],
        "autoplay": False,
    },
    "cascader": {"data": ITEMS, "value": "one"},
    "check_picker": {"items": ITEMS, "value": ["one"]},
    "check_tree": {"data": ITEMS, "value": ["one"]},
    "check_tree_picker": {"data": ITEMS, "value": ["one"]},
    "date_input": {"value": DAY},
    "date_picker": {"value": DAY},
    "date_range_input": {"value": (DAY, DAY)},
    "date_range_picker": {"value": (DAY, DAY)},
    "multi_cascade_tree": {"data": ITEMS, "value": ["one"]},
    "pin_input": {"length": 4, "value": "1111"},
    "radio_tile": {"options": ITEMS, "value": "one"},
    "select_picker": {"items": ITEMS, "value": "one"},
    "tag_picker": {"items": ITEMS, "value": ["one"]},
    "time_picker": {"value": dt.time(9, 30), "format": "HH:mm"},
    "time_range_picker": {"value": (dt.time(9, 30), dt.time(9, 30))},
    "tree_picker": {"data": ITEMS, "value": "one"},
}

if "creatable" in st.query_params:
    more = [{"label": "six", "value": "six"}] if st.checkbox("more") else []
    COMPONENTS["tag_picker"] |= {"creatable": True, "items": ITEMS + more}

name = st.query_params.get("component", "radio_tile")
how = st.query_params.get("how", "popover")
st.session_state.runs = st.session_state.get("runs", 0) + 1
st.session_state.setdefault("changes", 0)


def count():
    st.session_state.changes += 1
    if "undo" in st.query_params:
        st.session_state["it"] = {"selected_value": "one"}


def component(**kwargs):
    if "nokey" not in st.query_params:
        kwargs.setdefault("key", "it")
    value = getattr(st_rsuite, name)(
        **{**COMPONENTS[name], "on_change": count, **kwargs}
    )
    st.session_state.value = value
    return value


def echo(testid):
    st.html(
        f"<pre data-testid='{testid}'>value={st.session_state.get('value')} "
        f"changes={st.session_state.changes}</pre>"
    )


st.button("rerun")
if st.button("clear"):
    st.session_state.clear()
    st.session_state.update(runs=0, changes=0)
if st.button("set three"):
    st_rsuite.set_value("it", "three")
st.session_state.pop("value", None)

if how == "popover":
    with st.popover("open"):
        component()
elif how == "popover form":
    with st.form("form"):
        with st.popover("open"):
            component()
        st.form_submit_button("submit")
elif how == "form":
    with st.form("form"):
        component()
        st.form_submit_button("submit")
elif how == "tabs":
    first, second = st.tabs(["first", "second"])
    with first:
        component()
    second.write("nothing here")
elif how == "expander":
    with st.expander("open"):
        component()
elif how == "dialog":

    @st.dialog("dialog")
    def show():
        component()
        echo("inner")

    if st.button("open"):
        show()
elif how == "moved":
    left, right = st.container(), st.container()
    with right if st.checkbox("move") else left:
        component()
elif how == "gone":
    if not st.checkbox("hide"):
        component()
elif how == "twins":
    # The same without a key, which Streamlit tells apart by where they are.
    values = st.session_state.setdefault("values", {})

    @st.fragment
    def twin(where):
        values[where] = component(key=None)
        st.html(f"<pre data-testid='{where}'>{values[where]}</pre>")

    if not st.checkbox("hide"):
        twin("main")
    with st.sidebar:
        twin("sidebar")
    with st.form("form"):
        st.form_submit_button("submit")
        values["form"] = component(key=None)
    if st.checkbox("one more"):
        component(key=None)
elif how == "value":
    with st.popover("open"):
        component(value="three" if st.checkbox("other") else "one")

echo("echo")
st.html(f"<pre data-testid='keys'>{sorted(st.session_state)}</pre>")
st.html(f"<pre data-testid='runs'>{st.session_state.runs}</pre>")
if how == "error" and not st.checkbox("fail"):
    component()
    echo("inner")
elif how == "error":
    raise ValueError("broken")
