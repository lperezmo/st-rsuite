"""Streamlit fixture app for the set_value e2e test."""

import streamlit as st

from st_rsuite import carousel, radio_tile, set_value
from st_rsuite._set_value import settable
from st_rsuite.radio_tile import _component as tiles

OPTIONS = [{"label": name, "value": name} for name in ("one", "two", "three")]

st.session_state.runs = st.session_state.get("runs", 0) + 1
st.session_state.setdefault("changes", 0)


def count():
    st.session_state.changes += 1


if st.button("set two"):
    set_value("tile", "two")
if st.button("reset"):
    set_value("tile", "one")
st.button("rerun")

value = radio_tile(options=OPTIONS, value="one", key="tile", on_change=count)
st.html(
    f"<pre data-testid='echo'>value={value} changes={st.session_state.changes}</pre>"
)

if st.checkbox("hold"):
    set_value("held", "three")
held = radio_tile(options=OPTIONS, value="one", key="held")
st.html(f"<pre data-testid='held'>held={held}</pre>")
st.html(f"<pre data-testid='runs'>{st.session_state.runs}</pre>")

if st.button("set form"):
    set_value("sent", "two")
with st.form("form"):
    sent = radio_tile(options=OPTIONS, value="one", key="sent")
    st.form_submit_button("submit")
st.html(f"<pre data-testid='sent'>sent={sent}</pre>")


# No st-rsuite component refuses a value because of its other settings, so this
# one does, on the frontend of radio_tile.
@settable("value")
def limited_tile(*, value, options, key, on_change=lambda: None):
    names = [option["value"] for option in options]
    if value not in names:
        raise ValueError("value must be one of the options")
    result = tiles(
        key=key,
        default={"selected_value": value},
        data={"options": options, "value": value, "inline": False, "disabled": False},
        on_selected_value_change=on_change,
    )
    selected = result["selected_value"]
    return selected if selected in names else value


def count_limited():
    st.session_state.limited_changes = st.session_state.get("limited_changes", 0) + 1


if st.button("set limited"):
    set_value("limited", "three")
    set_value("limited-sent", "three")
    set_value("limited-shown", "three")
fewer = st.checkbox("fewer")
with st.popover("open limited"):
    limited = limited_tile(
        value="one",
        options=OPTIONS[:2] if fewer else OPTIONS,
        key="limited",
        on_change=count_limited,
    )
st.html(
    f"<pre data-testid='limited'>limited={limited} "
    f"changes={st.session_state.get('limited_changes', 0)}</pre>"
)

with st.form("limited form"):
    limited_sent = limited_tile(
        value="one", options=OPTIONS[:2] if fewer else OPTIONS, key="limited-sent"
    )
    st.form_submit_button("submit limited")
st.html(f"<pre data-testid='limited-form'>sent={limited_sent}</pre>")

limited_shown = limited_tile(
    value="one", options=OPTIONS[:2] if fewer else OPTIONS, key="limited-shown"
)
st.html(f"<pre data-testid='limited-shown'>shown={limited_shown}</pre>")

# Last, since the error ends the run.
if st.button("set slide"):
    set_value("slides", 2)
slides = [{"content": name} for name in ("a", "b", "c")]
if st.checkbox("broken"):
    slides.append({"src": 5})
slide = carousel(slides, autoplay=False, key="slides")
st.html(f"<pre data-testid='slides'>slide={slide}</pre>")
