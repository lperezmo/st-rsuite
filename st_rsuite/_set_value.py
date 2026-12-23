"""Let an app set the value of a keyed component at any time.

``value=`` is where a component starts. Once a keyed component has been
rendered, Streamlit keeps its state, and a changed ``value=`` no longer reaches
what the component returns. ``set_value`` is the explicit way to replace it.
"""

from __future__ import annotations

import copy
import functools
import inspect
import uuid
from collections.abc import Callable, Mapping
from contextvars import ContextVar
from typing import Any, ParamSpec, TypeVar

import streamlit as st

P = ParamSpec("P")
R = TypeVar("R")

# Streamlit leaves keys with this prefix out when an app loops over
# st.session_state, and drops them with the session.
_REQUESTS_KEY = "$$STREAMLIT_INTERNAL_KEY_ST_RSUITE_SET_VALUE"

_checking: ContextVar[bool] = ContextVar("st_rsuite_checking_set_value", default=False)


class _Checked(BaseException):
    """Carries what a component would have sent, instead of rendering it."""

    def __init__(self, state: Mapping[str, Any], data: Mapping[str, Any]) -> None:
        self.state = state
        self.data = data


def set_value(key: str | int, value: Any) -> None:
    """Set the value of the component with this ``key``.

    The component shows and returns ``value`` from its next render on, whatever
    the user selected before, until the user changes it again. Call it before
    the component in the script or in a callback to have it apply in the same
    run; after the component it applies in the next one.

    ``value`` takes what the component's ``value`` parameter takes and is
    checked by the component when it renders. ``on_change`` is not called.
    """
    if isinstance(key, bool) or not isinstance(key, (str, int)):
        raise TypeError("key must be the component's key")
    # A new dict, since changes inside a stored one can go unnoticed.
    requests = dict(st.session_state.get(_REQUESTS_KEY, {}))
    requests[str(key)] = {"value": copy.deepcopy(value)}
    st.session_state[_REQUESTS_KEY] = requests


def _requests() -> dict[str, dict[str, Any]]:
    return st.session_state.get(_REQUESTS_KEY, {})


def _check(func: Callable[..., Any], bound: inspect.BoundArguments) -> _Checked:
    """Run a component function up to where it would render."""
    token = _checking.set(True)
    try:
        func(*bound.args, **bound.kwargs)
    except _Checked as checked:
        return checked
    finally:
        _checking.reset(token)
    raise RuntimeError("the component did not render")


def settable(
    *data_keys: str, param: str = "value"
) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """Let ``set_value`` replace ``param`` of a component function.

    ``data_keys`` are the entries of the frontend data made from ``param``.
    """

    def decorate(func: Callable[P, R]) -> Callable[P, R]:
        signature = inspect.signature(func)

        @functools.wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            key = kwargs.get("key")
            if key is None and args:
                key = signature.bind_partial(*args).arguments.get("key")
            request = None if key is None else _requests().get(str(key))
            if request is not None and "value" in request:
                # Forget it first, so a value that is refused is refused once.
                _requests().pop(str(key))
                bound = signature.bind(*args, **kwargs)
                given = _check(func, bound)
                bound.arguments[param] = request["value"]
                checked = _check(func, bound)
                for name, value in checked.state.items():
                    if isinstance(value, list) != isinstance(given.state[name], list):
                        raise ValueError(
                            f"set_value() for {key!r} must have the shape of its "
                            f"{param}: one value, or several"
                        )
                st.session_state[str(key)] = copy.deepcopy(dict(checked.state))
                _requests()[str(key)] = {
                    "id": uuid.uuid4().hex,
                    "state": checked.state,
                    "data": {name: checked.data[name] for name in data_keys},
                }
            return func(*args, **kwargs)

        return wrapper

    return decorate


def with_set_value(render: Callable[..., Any]) -> Callable[..., Any]:
    """Pass the last ``set_value`` of a component on to its frontend."""

    def wrapper(**kwargs: Any) -> Any:
        if _checking.get():
            raise _Checked(kwargs["default"], kwargs["data"])
        key = kwargs.get("key")
        request = None if key is None else _requests().get(str(key))
        if request is not None:
            if "value" in request:
                _requests().pop(str(key))
                raise ValueError(
                    f"set_value() does not support the component with key {key!r}"
                )
            if str(key) in st.session_state:
                kwargs["data"] = {**kwargs["data"], "setValue": request}
            else:
                # Streamlit dropped the state, so the component starts over.
                _requests().pop(str(key))
        return render(**kwargs)

    return wrapper
