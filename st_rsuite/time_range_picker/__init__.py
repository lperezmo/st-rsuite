"""RSuite TimeRangePicker component for Streamlit."""

from __future__ import annotations

from collections.abc import Callable
from datetime import time

from st_rsuite._callbacks import single_fire
from st_rsuite._component import bind_kind
from st_rsuite._set_value import settable

_component = bind_kind("time_range_picker")


@settable("startValue", "endValue")
def time_range_picker(
    label: str = "",
    value: tuple[time | str | None, time | str | None] | None = None,
    format: str = "HH:mm",
    character: str = " ~ ",
    appearance: str = "default",
    size: str = "md",
    placeholder: str = "",
    placement: str = "bottomStart",
    disabled: bool = False,
    cleanable: bool = True,
    block: bool = False,
    show_meridiem: bool = False,
    editable: bool = True,
    loading: bool = False,
    help: str | None = None,
    min_hour: int | None = None,
    max_hour: int | None = None,
    hidden_hours: list[int] | None = None,
    hidden_minutes: list[int] | None = None,
    hidden_seconds: list[int] | None = None,
    locale: str | None = None,
    on_change: Callable | None = None,
    key: str | None = None,
) -> tuple[time | None, time | None]:
    """A time range picker with popup powered by RSuite.

    Parameters
    ----------
    label : str
        Label displayed at the start of the toggle.
    value : tuple of (time/str/None, time/str/None) or None
        Default time range.
    format : str
        Time format string (e.g. 'HH:mm', 'hh:mm aa').
    character : str
        Separator between start and end times.
    appearance : str
        Visual style: 'default' or 'subtle'.
    size : str
        Component size: 'lg', 'md', 'sm', or 'xs'.
    placeholder : str
        Placeholder text.
    placement : str
        Popup placement.
    disabled : bool
        Whether the picker is disabled.
    cleanable : bool
        Show clear button.
    block : bool
        Full width.
    show_meridiem : bool
        Show AM/PM for 12-hour format.
    editable : bool
        Allow typing the times into the input. When False the field is
        toggle-only. Default True.
    loading : bool
        Show a loading-state indicator on the control. Default False.
    help : str or None
        Tooltip shown on an info marker next to the label (like Streamlit's
        ``help=``). Requires a label to attach to.
    min_hour : int or None
        Earliest selectable hour (0-23, inclusive). Earlier hours are hidden.
    max_hour : int or None
        Latest selectable hour (0-23, inclusive). Later hours are hidden.
    hidden_hours : list of int or None
        Specific hours (0-23) to hide from the panels.
    hidden_minutes : list of int or None
        Specific minutes (0-59) to hide from the panels.
    hidden_seconds : list of int or None
        Specific seconds (0-59) to hide from the panels.
    locale : str or None
        RSuite locale key (e.g. 'ja_JP', 'zh_CN', 'es_ES'). None for English.
    on_change : callable or None
        Callback when the selected time range changes.
    key : str or None
        Unique widget key.

    Returns
    -------
    tuple of (time or None, time or None)
        The selected start and end times.
    """
    def _serialize(t):
        if t is None:
            return None
        if isinstance(t, time):
            return t.isoformat()
        return str(t)

    start_val = None
    end_val = None
    if value is not None:
        start_val = _serialize(value[0])
        end_val = _serialize(value[1])

    # Both ends share one callback: CCv2 dispatches per state key, so the end
    # time changing on its own must still reach on_change. single_fire keeps a
    # both-ends change from firing it twice.
    _fire_change = single_fire(on_change)

    result = _component(
        key=key,
        default={"start_time": start_val, "end_time": end_val},
        data={
            "label": label,
            "startValue": start_val,
            "endValue": end_val,
            "format": format,
            "character": character,
            "appearance": appearance,
            "size": size,
            "placeholder": placeholder,
            "placement": placement,
            "disabled": disabled,
            "cleanable": cleanable,
            "block": block,
            "showMeridiem": show_meridiem,
            "editable": editable,
            "loading": loading,
            "help": help,
            "minHour": min_hour,
            "maxHour": max_hour,
            "hiddenHours": hidden_hours or [],
            "hiddenMinutes": hidden_minutes or [],
            "hiddenSeconds": hidden_seconds or [],
            "locale": locale,
        },
        on_start_time_change=_fire_change,
        on_end_time_change=_fire_change,
    )

    def _parse(val):
        if not val:
            return None
        try:
            return time.fromisoformat(val)
        except (ValueError, TypeError):
            return None

    if result:
        return (_parse(result.get("start_time")), _parse(result.get("end_time")))
    return (None, None)
