"""Streamlit fixture app for the time-constraints e2e test.

Time pickers restricted to business hours, with a 24-hour and a 12-hour clock,
so the test can open the panels, check which hours they offer and pick one.
"""

from datetime import time

import streamlit as st

from st_rsuite import time_picker, time_range_picker

st.title("st-rsuite time constraints e2e")

tp = time_picker(
    label="business hours",
    value=time(9, 0),
    min_hour=9,
    max_hour=17,
    key="business_tp",
)
st.html(f"<pre data-testid='echo-tp'>tp={tp}</pre>")

tp12 = time_picker(
    label="12-hour clock",
    value=time(9, 0),
    min_hour=9,
    max_hour=17,
    show_meridiem=True,
    key="meridiem_tp",
)
st.html(f"<pre data-testid='echo-tp12'>tp12={tp12}</pre>")

trp12 = time_range_picker(
    label="12-hour range",
    value=(time(13, 0), time(14, 0)),
    min_hour=13,
    max_hour=17,
    show_meridiem=True,
    key="meridiem_trp",
)
st.html(f"<pre data-testid='echo-trp12'>trp12={[str(t) for t in trp12]}</pre>")

empty = time_range_picker(
    label="empty range", value=None, min_hour=9, max_hour=17, key="empty_trp"
)
st.html(f"<pre data-testid='echo-empty'>empty={[str(t) for t in empty]}</pre>")
