"""Tell the browser what a component's value is in Python.

The browser may mount a component again at any time, for example when a popover
opens. ``value=`` is only where the component started, so it cannot show what
the user selected before. Python says what that is with every render.
"""

from __future__ import annotations

import copy
import hashlib
import json
import uuid
from collections.abc import Mapping
from contextvars import ContextVar
from typing import Any

import streamlit as st

# Streamlit leaves keys with this prefix out when an app loops over
# st.session_state, and drops them with the session.
_PREFIX = "$$STREAMLIT_INTERNAL_KEY_ST_RSUITE_"
_SENT_KEY = f"{_PREFIX}CURRENT"

# What is kept about components that are gone.
_MOST_SENT = 1000

# The entries of the frontend data that carry the value, in the order of the
# component's state.
data_keys: ContextVar[tuple[str, ...]] = ContextVar("st_rsuite_data_keys", default=())


def key_without_one(default: Mapping[str, Any], data: Mapping[str, Any]) -> str:
    """A key for a component that the app gave none.

    Streamlit tells components without a key apart by everything they are given,
    so nothing could be added to ``data`` without starting them over. This key
    changes when what the app gives changes, as their identity does anyway.
    """
    given = json.dumps([default, data], sort_keys=True, default=repr)
    # Streamlit leaves components without a key out when an app loops over
    # st.session_state, and knows them by this ending.
    return f"{_PREFIX}{hashlib.sha256(given.encode()).hexdigest()}-None"


def current(
    key: str, default: Mapping[str, Any], request: Mapping[str, Any] | None
) -> dict[str, Any] | None:
    """The component's state in this run, for a browser that mounts it.

    ``id`` is new whenever that state is not what it was in the last run, or the
    component starts over. What the user does in the browser belongs to the id
    it had then, until Python has seen it.
    """
    names = data_keys.get()
    known = key in st.session_state
    state = st.session_state[key] if known else {}
    if not names or not isinstance(state, Mapping):
        return None
    state = {name: copy.deepcopy(state.get(name, default[name])) for name in default}
    if request is not None and request["data"] is None and state == request["state"]:
        # The component no longer takes this value, and returns value= instead.
        return None
    show = None if request is None else request["show"]
    sent = st.session_state.get(_SENT_KEY, {})
    last = sent.get(key)
    if last is None or not known or last["state"] != state or last["show"] != show:
        last = {"id": uuid.uuid4().hex, "state": state, "show": show}
        if len(sent) >= _MOST_SENT:
            sent = {name: sent[name] for name in sent if name in st.session_state}
        # A new dict, since changes inside a stored one can go unnoticed.
        st.session_state[_SENT_KEY] = {**sent, key: last}
    return {
        "id": last["id"],
        "state": state,
        "names": dict(zip(default, names, strict=True)),
    }
