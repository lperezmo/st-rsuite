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
from streamlit.errors import (
    StreamlitDuplicateElementId,
    StreamlitDuplicateElementKey,
)

from st_rsuite import _current

P = ParamSpec("P")
R = TypeVar("R")

# Streamlit leaves keys with this prefix out when an app loops over
# st.session_state, and drops them with the session.
_REQUESTS_KEY = "$$STREAMLIT_INTERNAL_KEY_ST_RSUITE_SET_VALUE"

# The browser adds this to the component's state once it shows a set value. A
# state without the last id is from before that value, and does not count.
_ID = "set_value_id"

# How often ``value=`` may take over in runs that follow from each other. Each
# confirmation brings about a run, which may move the limits again, so without an
# end an app could rerun forever.
_MOST_TURNS = 5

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
    requests = dict(_requests())
    requests[str(key)] = {
        **requests.get(str(key), {}),
        "value": copy.deepcopy(value),
    }
    st.session_state[_REQUESTS_KEY] = requests


def _requests() -> dict[str, dict[str, Any]]:
    return st.session_state.get(_REQUESTS_KEY, {})


def _browser_state(key: str) -> tuple[dict[str, Any], str | None]:
    """The component's state, and the id of the set value it comes after."""
    state = dict(st.session_state.get(key) or {})
    return state, state.pop(_ID, None)


def _turns(request: Mapping[str, Any]) -> dict[str, Any]:
    """How often ``value=`` took over in the chain of runs this one belongs to."""
    if all(other.get("confirmed", True) for other in _requests().values()):
        # No confirmation brought this run about, so it starts a new chain.
        return {"turns": 0}
    return {name: request[name] for name in ("turns", "counted") if name in request}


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


def _accept(
    key: str,
    func: Callable[..., Any],
    bound: inspect.BoundArguments,
    param: str,
    data_keys: tuple[str, ...],
) -> None:
    """Turn the value waiting for this component into what its browser half gets."""
    request = _requests()[key]
    value = request["value"]
    try:
        given = _check(func, bound)
        bound.arguments[param] = value
        checked = _check(func, bound)
        for name, new in checked.state.items():
            if isinstance(new, list) != isinstance(given.state[name], list):
                raise ValueError(
                    f"set_value() for {key!r} must have the shape of its "
                    f"{param}: one value, or several"
                )
    except Exception:
        # Refused, once. A rerun that stops this one is no Exception: the value
        # then waits for the next run.
        request.pop("value")
        if "id" not in request:
            _requests().pop(key)
        raise
    state = copy.deepcopy(dict(checked.state))
    current, seen = _browser_state(key)
    # An app may set the same value in every run. The browser confirms each new
    # id with a rerun, so that must not make one while nothing has changed.
    same = (
        request.get("state") == state
        and not request.get("late")
        and (seen != request["id"] or current == state)
    )
    _requests()[key] = {
        "id": request["id"] if same else uuid.uuid4().hex,
        "confirmed": same and request["confirmed"],
        "show": uuid.uuid4().hex,
        "state": state,
        "data": {name: checked.data[name] for name in data_keys},
        "accepted": value,
        **_turns(request),
    }
    st.session_state[key] = {
        **copy.deepcopy(state),
        **({_ID: seen} if seen is not None else {}),
    }


def _follows_value(key: str, request: Mapping[str, Any]) -> bool:
    """Whether ``value=`` took over from a set value and is not confirmed yet.

    Until it is, the component follows changes of ``value=``. It stops at the
    first confirmation of any of them: each confirmation comes with a rerun, so
    a ``value=`` that is new in every run could otherwise go on forever.
    """
    return (
        "issued" in request
        and not request["confirmed"]
        and _browser_state(key)[1] not in request["issued"]
    )


def _give_way(
    key: str,
    func: Callable[..., Any],
    bound: inspect.BoundArguments,
    param: str,
    data_keys: tuple[str, ...],
) -> None:
    """Let ``value=`` count again: the component no longer takes the set value.

    For example after its limits changed.
    """
    request = _requests()[key]
    # Raises when the component takes ``value=`` no more than the set value. Then
    # something else is wrong, and the set value still counts once that is fixed.
    given = _check(func, bound)
    current, seen = _browser_state(key)
    issued = request.get("issued", {})
    confirmed = request["confirmed"] or seen == request["id"]
    if confirmed and current != request["state"]:
        # The user went on from it, so what is on screen stays, as without
        # set_value: also when the component does not take that either.
        request["data"] = None
        return
    chain = _turns(request)
    turns = chain.get("turns", 0)
    # The browser answers once with each id.
    if (confirmed or seen in issued) and seen != chain.get("counted"):
        turns += 1
    if key not in st.session_state or turns > _MOST_TURNS:
        request["data"] = None
        request["show"] = uuid.uuid4().hex
        if not confirmed:
            # The confirmations of the last ids are still to come.
            request["confirmed"] = request["late"] = True
        return
    # The browser still has the set value, or may confirm it later, now or after
    # a remount. A new id makes that one too late, and has the browser confirm
    # value= instead.
    if confirmed:
        issued = {}
    state = copy.deepcopy(dict(given.state))
    if issued and request["state"] == state:
        return
    new_id = uuid.uuid4().hex
    _requests()[key] = {
        "id": new_id,
        "confirmed": False,
        "show": uuid.uuid4().hex,
        "state": state,
        "data": {name: given.data[name] for name in data_keys},
        "accepted": copy.deepcopy(bound.arguments[param]),
        # Only the last ones can still be on their way.
        "issued": dict([*issued.items(), (new_id, state)][-100:]),
        "turns": turns,
        "counted": seen,
    }
    st.session_state[key] = {
        **copy.deepcopy(state),
        **({_ID: seen} if seen is not None else {}),
    }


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
            if request is not None:
                bound = signature.bind(*args, **kwargs)
                if "value" in request:
                    _accept(str(key), func, bound, param, data_keys)
                elif _follows_value(str(key), request):
                    bound.apply_defaults()
                    _give_way(str(key), func, bound, param, data_keys)
                elif request["data"] is not None:
                    bound.arguments[param] = request["accepted"]
                    try:
                        _check(func, bound)
                    except (TypeError, ValueError):
                        bound = signature.bind(*args, **kwargs)
                        bound.apply_defaults()
                        _give_way(str(key), func, bound, param, data_keys)
            token = _current.data_keys.set(data_keys)
            try:
                return func(*args, **kwargs)
            finally:
                _current.data_keys.reset(token)

        return wrapper

    return decorate


def _without_set_values(key: str, callback: Callable[..., Any]) -> Callable[..., Any]:
    """Call ``callback`` only for changes the user made."""

    @functools.wraps(callback)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        request = _requests().get(key)
        if request is not None and not request.get("confirmed", True):
            state, seen = _browser_state(key)
            if seen != request["id"] or state == request["state"]:
                return None
            # The user went on from the set value, and may come back to it before
            # the component renders.
            request["confirmed"] = True
        elif request is not None and request.get("late"):
            state, seen = _browser_state(key)
            if state == request.get("issued", {}).get(seen):
                return None
            if seen == request["id"]:
                request["late"] = False
        return callback(*args, **kwargs)

    return wrapper


def with_set_value(render: Callable[..., Any]) -> Callable[..., Any]:
    """Pass the value a component has in Python on to its frontend, and the last
    ``set_value``."""

    def with_key(**kwargs: Any) -> Any:
        key = str(kwargs["key"])
        request = _sent_request(key)
        extra = {
            "setValue": request
            and {
                name: request[name]
                for name in ("id", "confirmed", "show", "state", "data")
            },
            "current": _current.current(key, kwargs["default"], request),
        }
        kwargs["data"] = {
            **kwargs["data"],
            **{name: value for name, value in extra.items() if value is not None},
        }
        noting = _current.noting(key, kwargs["default"])
        for name, value in kwargs.items():
            if name.startswith("on_") and callable(value):
                kwargs[name] = noting(_without_set_values(key, value))
        return render(**kwargs)

    def wrapper(**kwargs: Any) -> Any:
        if _checking.get():
            raise _Checked(kwargs["default"], kwargs["data"])
        key = kwargs.get("key")
        if key is not None and (str(key) or "" in _requests()):
            return with_key(**kwargs)
        # Streamlit renders components with an empty key, but later versions
        # refuse to look up the state of one.
        if key is None and _current.data_keys.get():
            key = _current.key_without_one(kwargs["default"], kwargs["data"])
            if key is not None:
                try:
                    return with_key(**{**kwargs, "key": key})
                except StreamlitDuplicateElementKey:
                    # The app knows nothing of this key.
                    raise StreamlitDuplicateElementId("bidi_component") from None
        return render(**kwargs)

    return wrapper


def _sent_request(key: str) -> dict[str, Any] | None:
    """The last ``set_value`` of this component, brought up to date."""
    request = _requests().get(key)
    if request is None:
        return None
    if "value" in request:
        _requests().pop(key)
        raise ValueError(f"set_value() does not support the component with key {key!r}")
    if key not in st.session_state:
        # Streamlit dropped the state, so the component starts over.
        _requests().pop(key)
        return None
    state, seen = _browser_state(key)
    if seen == request["id"]:
        # No callback runs when the browser confirms what Python already has.
        _current.sent_back(key, state)
    if not request["confirmed"]:
        if seen == request["id"]:
            request["confirmed"] = True
        elif state != request["state"]:
            # The browser has not shown it yet: it may not have had the time, or
            # the component is in a closed popover or an unsent form.
            st.session_state[key] = copy.deepcopy(request["state"])
    return request
