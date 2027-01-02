"""Tell the browser what a component's value is in Python.

The browser may mount a component again at any time, for example when a popover
opens. ``value=`` is only where the component started, so it cannot show what
the user selected before.

Python sends the value the component had when it started, or since something
other than the user changed it. The browser adds what the user selected since.
So nothing is sent again after every change, however much data a component has.
"""

from __future__ import annotations

import copy
import functools
import hashlib
import json
import threading
import uuid
from collections.abc import Callable, Mapping
from contextvars import ContextVar
from typing import Any

import streamlit as st
from streamlit.runtime.scriptrunner import get_script_run_ctx

# Streamlit leaves keys with this prefix out when an app loops over
# st.session_state, and drops them with the session.
_PREFIX = "$$STREAMLIT_INTERNAL_KEY_ST_RSUITE_"
_SENT_KEY = f"{_PREFIX}CURRENT"
_LIMIT_KEY = f"{_PREFIX}CURRENT_LIMIT"

# From how many components on the ones that are gone are forgotten.
_MOST_SENT = 1000

# What the browser last sent, as a digest, by session and component. It sends that
# again in every run, also after the app cleared its session state or wrote
# another value there. So this cannot be kept in the session state.
_last_sent_back: dict[tuple[str, str], str] = {}
_MOST_SENT_BACK = 10_000
_sent_back_lock = threading.Lock()

# Streamlit 1.51 tells components without a key apart by where they are only,
# later versions also by everything they are given.
_ONLY_PLACE_COUNTS = st.__version__.startswith("1.51.")

# The entries of the frontend data that carry the value, in the order of the
# component's state.
data_keys: ContextVar[tuple[str, ...]] = ContextVar("st_rsuite_data_keys", default=())


def key_without_one(default: Mapping[str, Any], data: Mapping[str, Any]) -> str | None:
    """A key for a component that the app gave none, or None if there can be none.

    Nothing could be added to the ``data`` of a component without a key without
    starting it over. This key stays the same for as long as the component would
    be the same without one.
    """
    try:
        from streamlit.elements.lib.form_utils import current_form_id

        place = [st._main._active_dg._root_container, current_form_id(st._main)]
    except (AttributeError, ImportError, TypeError, ValueError):
        # These are private to Streamlit, so a later version may change them.
        # The component then works as it did without this key.
        return None
    given = [data.get("kind")] if _ONLY_PLACE_COUNTS else [default, data]
    # Streamlit leaves components without a key out when an app loops over
    # st.session_state, and knows them by this ending.
    return f"{_PREFIX}{_digest([place, given])}-None"


def _state(key: str, default: Mapping[str, Any]) -> dict[str, Any] | None:
    state = st.session_state.get(key, {})
    if not isinstance(state, Mapping):
        return None
    return {name: copy.deepcopy(state.get(name, default[name])) for name in default}


def _session_and(key: str) -> tuple[str, str]:
    ctx = get_script_run_ctx(suppress_warning=True)
    return ("" if ctx is None else ctx.session_id, key)


def _digest(given: Any) -> str:
    try:
        text = json.dumps(given, sort_keys=True, default=repr)
    except TypeError:
        # Keys of several types have no order.
        text = repr(given)
    return hashlib.sha256(text.encode()).hexdigest()


def sent_back(key: str, state: Mapping[str, Any] | None) -> str:
    """Remember what the browser has, and sends again."""
    digest = _digest(state)
    session_and_key = _session_and(key)
    with _sent_back_lock:
        _last_sent_back.pop(session_and_key, None)
        _last_sent_back[session_and_key] = digest
        if len(_last_sent_back) > _MOST_SENT_BACK:
            del _last_sent_back[next(iter(_last_sent_back))]
    return digest


def _save(key: str, sent: Mapping[str, Any]) -> None:
    others = st.session_state.get(_SENT_KEY, {})
    if len(others) >= st.session_state.get(_LIMIT_KEY, _MOST_SENT):
        others = {name: others[name] for name in others if name in st.session_state}
        # Looking all of them up takes long, so not again for every component of
        # an app that has this many.
        st.session_state[_LIMIT_KEY] = max(_MOST_SENT, 2 * len(others))
    # A new dict, since changes inside a stored one can go unnoticed.
    st.session_state[_SENT_KEY] = {**others, key: sent}


def current(
    key: str, default: Mapping[str, Any], request: Mapping[str, Any] | None
) -> dict[str, Any] | None:
    """What a browser that mounts the component starts from.

    ``id`` is new when the component starts over, the app sets its value or
    something else in Python changes it. What the user does in the browser
    belongs to the id it had then.
    """
    names = data_keys.get()
    state = _state(key, default)
    if not names or state is None:
        return None
    show = None if request is None else request["show"]
    sent = st.session_state.get(_SENT_KEY, {}).get(key)
    if (
        sent is None
        or key not in st.session_state
        or sent["show"] != show
        or sent["now"] != state
    ):
        # A value the component no longer takes is not what it returns.
        refused = request and request["data"] is None and state == request["state"]
        sent = {
            "id": uuid.uuid4().hex,
            "state": {} if refused else state,
            "now": state,
            "show": show,
            # Not something the user selects after this.
            "old": _last_sent_back.get(_session_and(key)),
        }
        _save(key, sent)
    return {
        "id": sent["id"],
        "state": sent["state"],
        "names": dict(zip(default, names, strict=True)),
    }


def noting(
    key: str, default: Mapping[str, Any]
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Have a component's callbacks note what the browser changed first.

    Once, since after the first one a callback of the app may have changed it
    too. Like ``single_fire``, this relies on new callbacks in every run.
    """
    noted = False

    def decorate(callback: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(callback)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            nonlocal noted
            if not noted:
                noted = True
                _note(key, default)
            return callback(*args, **kwargs)

        return wrapper

    return decorate


def _note(key: str, default: Mapping[str, Any]) -> None:
    """Note that what the component is now comes from the user."""
    state = _state(key, default)
    digest = sent_back(key, state)
    sent = st.session_state.get(_SENT_KEY, {}).get(key)
    if sent is not None and sent["old"] != digest:
        _save(key, {**sent, "now": state, "old": None})
