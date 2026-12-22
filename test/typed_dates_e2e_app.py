"""Streamlit fixture app for the typed-dates e2e test.

Each field logs what its ``on_change`` saw. The first date_input gets its own
output back as ``value=``.
"""

from datetime import date, time

import streamlit as st

from st_rsuite import (
    date_input,
    date_picker,
    date_range_input,
    date_range_picker,
    time_picker,
    time_range_picker,
)

DAY, END = date(2026, 6, 15), date(2028, 6, 20)
NEXT = (date(2027, 1, 5), date(2029, 1, 9))
WIDGETS = {
    "date_input": (date_input, DAY),
    "date_range_input": (date_range_input, (DAY, END)),
    "date_picker": (date_picker, DAY),
    "date_range_picker": (date_range_picker, (DAY, END)),
    "time_picker": (time_picker, time(9, 30)),
    "time_range_picker": (time_range_picker, (time(9, 30), time(17, 0))),
}

state = st.session_state
state.setdefault("changes", dict.fromkeys(["fed", *WIDGETS], 0))


def count(name: str) -> None:
    state.changes[name] += 1


def echo(name: str, value: object) -> None:
    text = "|".join(map(str, value)) if isinstance(value, tuple) else str(value)
    st.html(
        f"<pre data-testid='echo-{name}'>{text} changes={state.changes[name]}</pre>"
    )


state["fed_value"] = date_input(
    value=state.get("fed_value", DAY), on_change=lambda: count("fed"), key="fed"
)
echo("fed", state.fed_value)

if st.button("set all"):
    state["second"] = True
if state.get("second"):
    for name, new in {
        "date_input": NEXT[0],
        "date_range_input": NEXT,
        "date_picker": NEXT[0],
        "date_range_picker": NEXT,
        "time_picker": time(10, 45),
        "time_range_picker": (time(10, 45), time(18, 15)),
    }.items():
        WIDGETS[name] = (WIDGETS[name][0], new)

for name, (widget, value) in WIDGETS.items():
    echo(name, widget(value=value, on_change=lambda n=name: count(n), key=name))
