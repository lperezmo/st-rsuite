"""Streamlit fixture app for the date-constraints e2e test.

Renders a date_picker constrained to a single week of June 2026 so the test can
open the calendar and assert that dates outside the range, plus explicitly
disabled dates and disabled weekdays, are non-selectable. The echoes let it
assert that typing such a date does not return it either.
"""

from datetime import date

import streamlit as st

from st_rsuite import date_picker, date_range_picker

st.title("st-rsuite date constraints e2e")

dp = date_picker(
    label="constrained",
    value=date(2026, 6, 22),
    min_date=date(2026, 6, 15),
    max_date=date(2026, 6, 26),
    disabled_dates=[date(2026, 6, 24)],
    disabled_weekdays=[5, 6],  # Saturday and Sunday
    key="constrained_dp",
)
st.html(f"<pre data-testid='echo-dp'>dp={dp}</pre>")

drp = date_range_picker(
    label="constrained range",
    value=(date(2026, 6, 16), date(2026, 6, 18)),
    min_date=date(2026, 6, 15),
    max_date=date(2026, 6, 26),
    disabled_dates=[date(2026, 6, 24)],
    key="constrained_drp",
)
st.html(f"<pre data-testid='echo-drp'>drp={drp[0]}..{drp[1]}</pre>")

month = date_picker(
    label="month",
    value=date(2026, 7, 1),
    format="yyyy-MM",
    min_date=date(2026, 6, 15),
    key="month_dp",
)
st.html(f"<pre data-testid='echo-month'>month={month}</pre>")

months = date_range_picker(
    label="months",
    value=(date(2026, 7, 1), date(2026, 8, 1)),
    format="yyyy-MM",
    min_date=date(2026, 6, 15),
    key="month_drp",
)
st.html(f"<pre data-testid='echo-months'>months={months[0]}..{months[1]}</pre>")

week = date_range_picker(
    label="working week",
    value=(date(2026, 6, 8), date(2026, 6, 14)),
    hover_range="week",
    one_tap=True,
    iso_week=True,
    disabled_weekdays=[5, 6],
    key="week_drp",
)
st.html(f"<pre data-testid='echo-week'>week={week[0]}..{week[1]}</pre>")

if st.button("set May 15"):
    st.session_state["app_value"] = date(2026, 5, 15)
app_set = date_picker(
    label="set by the app",
    value=st.session_state.get("app_value", date(2026, 6, 15)),
    max_date=date(2026, 6, 26),
    key="app_dp",
)
st.html(f"<pre data-testid='echo-app'>app={app_set}</pre>")
