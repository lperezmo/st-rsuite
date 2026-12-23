"""RSuite DateRangeInput component for Streamlit."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date

from st_rsuite._callbacks import single_fire
from st_rsuite._component import bind_kind
from st_rsuite._dates import serialize_date as _serialize
from st_rsuite._set_value import settable

_component = bind_kind("date_range_input")


@settable("startValue", "endValue")
def date_range_input(
    label: str = "",
    value: tuple[date | str | None, date | str | None] | None = None,
    format: str = "yyyy-MM-dd",
    character: str = " ~ ",
    size: str = "md",
    placeholder: str | None = None,
    disabled: bool = False,
    help: str | None = None,
    locale: str | None = None,
    on_change: Callable | None = None,
    key: str | None = None,
) -> tuple[date | None, date | None]:
    """A keyboard-driven date range input powered by RSuite.

    Users navigate and edit date segments for both start and end dates using
    arrow keys and typing. No calendar popup.

    Parameters
    ----------
    label : str
        Label displayed above the input.
    value : tuple of (date/str/None, date/str/None) or None
        Default date range.
    format : str
        Date format string (Unicode Technical Standard #35 tokens).
    character : str
        Separator between start and end dates.
    size : str
        Input size: 'lg', 'md', 'sm', or 'xs'.
    placeholder : str or None
        Placeholder text when empty.
    disabled : bool
        Whether the input is disabled.
    help : str or None
        Tooltip shown on an info marker next to the label (like Streamlit's
        ``help=``). Requires a label to attach to.
    locale : str or None
        RSuite locale key (e.g. 'ja_JP', 'zh_CN', 'es_ES'). None for English.
    on_change : callable or None
        Callback when the selected date range changes.
    key : str or None
        Unique widget key.

    Returns
    -------
    tuple of (date or None, date or None)
        The selected start and end dates.
    """
    start_val = None
    end_val = None
    if value is not None:
        start_val = _serialize(value[0])
        end_val = _serialize(value[1])

    # Both ends share one callback: CCv2 dispatches per state key, so the end
    # date changing on its own must still reach on_change. single_fire keeps a
    # both-ends change from firing it twice.
    _fire_change = single_fire(on_change)

    result = _component(
        key=key,
        default={"start_date": start_val, "end_date": end_val},
        data={
            "label": label,
            "startValue": start_val,
            "endValue": end_val,
            "format": format,
            "character": character,
            "size": size,
            "placeholder": placeholder or "",
            "disabled": disabled,
            "help": help,
            "locale": locale,
        },
        on_start_date_change=_fire_change,
        on_end_date_change=_fire_change,
    )

    def _parse(val):
        if not val:
            return None
        try:
            return date.fromisoformat(val)
        except (ValueError, TypeError):
            return None

    if result:
        return (_parse(result.get("start_date")), _parse(result.get("end_date")))
    return (None, None)
