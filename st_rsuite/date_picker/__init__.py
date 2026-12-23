"""RSuite DatePicker component for Streamlit."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime

from st_rsuite._component import bind_kind
from st_rsuite._dates import (
    format_has_time,
    parse_date_return,
    parse_datetime_return,
    serialize_datetime,
)
from st_rsuite._dates import serialize_date as _serialize
from st_rsuite._set_value import settable

_component = bind_kind("date_picker")


@settable("value")
def date_picker(
    label: str = "",
    value: date | datetime | str | None = None,
    format: str = "yyyy-MM-dd",
    appearance: str = "default",
    size: str = "md",
    placeholder: str = "",
    placement: str = "bottomStart",
    one_tap: bool = False,
    disabled: bool = False,
    cleanable: bool = True,
    block: bool = False,
    iso_week: bool = False,
    show_week_numbers: bool = False,
    editable: bool = True,
    loading: bool = False,
    help: str | None = None,
    min_date: date | str | None = None,
    max_date: date | str | None = None,
    disabled_dates: list[date | str] | None = None,
    disabled_weekdays: list[int] | None = None,
    limit_start_year: int | None = None,
    limit_end_year: int | None = None,
    calendar_default_date: date | datetime | str | None = None,
    locale: str | None = None,
    on_change: Callable | None = None,
    key: str | None = None,
    show_meridiem: bool = False,
) -> date | datetime | None:
    """A date picker with calendar popup powered by RSuite.

    Datetime mode
    -------------
    When ``format`` contains a time field, RSuite renders a time panel and the
    widget becomes a datetime picker: it returns a ``datetime`` instead of a
    ``date``, and ``value`` round-trips the time. The rule is RSuite's own: a
    format counts as a time format when it contains any of ``H h m s``
    anywhere, quoted literals included (``M`` is month and ``d`` is day, so
    those do not count).

    >>> when = date_picker(
    ...     label="Starts at",
    ...     value=datetime(2026, 6, 1, 9, 30),
    ...     format="yyyy-MM-dd HH:mm",
    ...     key="dp_datetime",
    ... )  # doctest: +SKIP
    >>> when  # doctest: +SKIP
    datetime.datetime(2026, 6, 1, 9, 30)

    Parameters
    ----------
    label : str
        Label displayed at the start of the toggle.
    value : date or datetime or str or None
        Default value. Accepts a ``date``, a ``datetime``, or an ISO string
        (``YYYY-MM-DD`` or ``YYYY-MM-DDTHH:MM:SS``). In datetime mode a plain
        date defaults the time to 00:00:00.
    format : str
        Date format string (Unicode Technical Standard #35 tokens). Including a
        time field (any of ``H h m s``) switches the widget to datetime mode.
    appearance : str
        Visual style: 'default' or 'subtle'.
    size : str
        Component size: 'lg', 'md', 'sm', or 'xs'.
    placeholder : str
        Placeholder text.
    placement : str
        Popup placement (e.g. 'bottomStart', 'topEnd').
    one_tap : bool
        Single-click select (skip OK button).
    disabled : bool
        Whether the picker is disabled.
    cleanable : bool
        Show clear button.
    block : bool
        Full width.
    iso_week : bool
        Weeks start on Monday (ISO 8601).
    show_week_numbers : bool
        Show week numbers in the calendar.
    editable : bool
        Allow typing the date into the input. When False the field is
        toggle-only (opens the calendar; no keyboard entry). Default True.
    loading : bool
        Show a loading-state indicator on the control. Default False.
    help : str or None
        Tooltip shown on an info marker next to the label (like Streamlit's
        ``help=``). Requires a label to attach to.
    min_date : date or str or None
        Earliest selectable date (inclusive). Earlier dates are disabled.
    max_date : date or str or None
        Latest selectable date (inclusive). Later dates are disabled.
    disabled_dates : list of date or str or None
        Individual dates to disable.
    disabled_weekdays : list of int or None
        Weekdays to disable, 0=Monday .. 6=Sunday (matching date.weekday()).
    limit_start_year : int or None
        Lower bound on the year navigable in the calendar, relative to the
        current selection.
    limit_end_year : int or None
        Upper bound on the year navigable in the calendar, relative to the
        current selection.
    calendar_default_date : date or datetime or str or None
        Which month the calendar opens on when there is no selection. Does not
        select a value.
    locale : str or None
        RSuite locale key (e.g. 'ja_JP', 'zh_CN', 'es_ES'). None for English.
    on_change : callable or None
        Callback when the selected date changes.
    key : str or None
        Unique widget key.
    show_meridiem : bool
        Show a 12-hour clock with an AM/PM column in the time panel. Pair it
        with a 12-hour ``format`` such as ``"yyyy-MM-dd hh:mm aa"``. Default
        False (24-hour clock).

    Returns
    -------
    date or datetime or None
        The selected value (a ``datetime`` in datetime mode), or None if
        nothing selected.
    """

    def _noop():
        pass

    with_time = format_has_time(format)
    # min/max/disabled dates stay day-granular: the frontend compares them on
    # the calendar day only, so a time component there would be meaningless.
    _serialize_value = serialize_datetime if with_time else _serialize

    result = _component(
        key=key,
        default={"selected_date": _serialize_value(value)},
        data={
            "label": label,
            "value": _serialize_value(value),
            "format": format,
            "withTime": with_time,
            "showMeridiem": show_meridiem,
            "appearance": appearance,
            "size": size,
            "placeholder": placeholder,
            "placement": placement,
            "oneTap": one_tap,
            "disabled": disabled,
            "cleanable": cleanable,
            "block": block,
            "isoWeek": iso_week,
            "showWeekNumbers": show_week_numbers,
            "editable": editable,
            "loading": loading,
            "help": help,
            "minDate": _serialize(min_date),
            "maxDate": _serialize(max_date),
            "disabledDates": [_serialize(d) for d in (disabled_dates or [])],
            "disabledWeekdays": disabled_weekdays or [],
            "limitStartYear": limit_start_year,
            "limitEndYear": limit_end_year,
            "calendarDefaultDate": _serialize_value(calendar_default_date),
            "locale": locale,
        },
        on_selected_date_change=on_change or _noop,
    )

    selected = result.get("selected_date") if result else None
    if with_time:
        return parse_datetime_return(selected)
    return parse_date_return(selected)
