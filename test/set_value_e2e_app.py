"""Streamlit fixture app for the set_value e2e test."""

import streamlit as st

from st_rsuite import radio_tile, set_value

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
