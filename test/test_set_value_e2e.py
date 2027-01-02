"""``set_value`` in a browser: the widget and Python show the value the app set,
whatever the user picked before, and the user can change it again."""

from pathlib import Path

import pytest
import streamlit as st
from packaging.version import Version
from playwright.sync_api import Page, expect

from e2e_utils import StreamlitRunner

pytestmark = pytest.mark.browser

# Older versions mount the content of a closed popover again, out of sight.
_CLOSED_POPOVER_UNMOUNTS = Version("1.59")

FIXTURE_APP = Path(__file__).parent / "set_value_e2e_app.py"


@pytest.fixture(autouse=True, scope="module")
def streamlit_app():
    with StreamlitRunner(FIXTURE_APP) as runner:
        yield runner


@pytest.fixture(autouse=True)
def go_to_app(page: Page, streamlit_app: StreamlitRunner):
    page.goto(streamlit_app.server_url)
    expect(page.get_by_test_id("echo")).to_be_attached(timeout=60000)
    expect(_tile(page, "tile", "one")).to_be_checked()


def _tile(page: Page, key: str, name: str):
    return page.locator(f".st-key-{key}").get_by_role("radio", name=name)


def _pick(page: Page, key: str, name: str):
    page.locator(f".st-key-{key}").get_by_text(name, exact=True).click()


def _is(page: Page, name: str, changes: int):
    expect(page.get_by_test_id("echo")).to_have_text(f"value={name} changes={changes}")
    expect(_tile(page, "tile", name)).to_be_checked()


def test_the_app_and_the_user_take_turns(page: Page):
    page.get_by_role("button", name="set two").click()
    _is(page, "two", 0)
    _pick(page, "tile", "three")
    _is(page, "three", 1)
    page.get_by_role("button", name="set two").click()
    _is(page, "two", 1)
    # value= never changed, so this only works if it is told apart from it.
    page.get_by_role("button", name="reset").click()
    _is(page, "one", 1)
    page.get_by_role("button", name="rerun").click()
    page.wait_for_timeout(500)
    _is(page, "one", 1)


def test_the_same_value_on_every_run_does_not_rerun_forever(page: Page):
    page.get_by_text("hold").click()
    expect(page.get_by_test_id("held")).to_have_text("held=three")
    page.wait_for_timeout(1000)
    runs = page.get_by_test_id("runs").inner_text()
    page.wait_for_timeout(1500)
    assert page.get_by_test_id("runs").inner_text() == runs
    _pick(page, "held", "two")
    expect(_tile(page, "held", "three")).to_be_checked()
    expect(page.get_by_test_id("held")).to_have_text("held=three")


def test_a_form_sends_what_is_on_screen(page: Page):
    set_form = page.get_by_role("button", name="set form")
    submit = page.get_by_role("button", name="submit", exact=True)
    set_form.click()
    expect(_tile(page, "sent", "two")).to_be_checked()
    _pick(page, "sent", "three")
    set_form.click()
    expect(_tile(page, "sent", "two")).to_be_checked()
    submit.click()
    page.wait_for_timeout(500)
    expect(page.get_by_test_id("sent")).to_have_text("sent=two")
    set_form.click()
    _pick(page, "sent", "three")
    submit.click()
    expect(page.get_by_test_id("sent")).to_have_text("sent=three")


def test_a_value_refused_while_out_of_sight_does_not_come_back(page: Page):
    popover = page.get_by_role("button", name="open limited")
    echo = page.get_by_test_id("limited")
    popover.click()
    expect(_tile(page, "limited", "one")).to_be_checked()
    page.keyboard.press("Escape")
    mounted = page.locator(".st-key-limited input")
    if Version(st.__version__) >= _CLOSED_POPOVER_UNMOUNTS:
        # Nothing on the page can confirm it.
        expect(mounted).to_have_count(0)
    else:
        # The component confirms it out of sight. Nothing may come of that.
        page.wait_for_timeout(500)
    page.get_by_role("button", name="set limited").click()
    expect(echo).to_have_text("limited=three changes=0")
    page.get_by_text("fewer").click()
    expect(echo).to_have_text("limited=one changes=0")
    # On screen again, where it can be confirmed on every version.
    popover.click()
    expect(_tile(page, "limited", "one")).to_be_checked()
    page.wait_for_timeout(500)
    page.keyboard.press("Escape")
    page.get_by_text("fewer").click()
    page.wait_for_timeout(500)
    expect(echo).to_have_text("limited=one changes=0")
    popover.click()
    expect(_tile(page, "limited", "one")).to_be_checked()
    _pick(page, "limited", "three")
    expect(echo).to_have_text("limited=three changes=1")


def test_a_form_does_not_send_a_value_that_was_refused(page: Page):
    echo = page.get_by_test_id("limited-form")
    page.get_by_role("button", name="set limited").click()
    expect(echo).to_have_text("sent=three")
    expect(_tile(page, "limited-sent", "three")).to_be_checked()
    page.get_by_text("fewer").click()
    expect(echo).to_have_text("sent=one")
    expect(_tile(page, "limited-sent", "one")).to_be_checked()
    page.get_by_role("button", name="submit limited").click()
    page.wait_for_timeout(500)
    page.get_by_text("fewer").click()
    expect(_tile(page, "limited-sent", "three")).to_be_attached()
    page.wait_for_timeout(500)
    expect(echo).to_have_text("sent=one")
    expect(_tile(page, "limited-sent", "one")).to_be_checked()
    _pick(page, "limited-sent", "two")
    page.get_by_role("button", name="submit limited").click()
    expect(echo).to_have_text("sent=two")


def test_a_refused_value_on_screen_does_not_come_back(page: Page):
    echo = page.get_by_test_id("limited-shown")
    page.get_by_role("button", name="set limited").click()
    expect(echo).to_have_text("shown=three")
    expect(_tile(page, "limited-shown", "three")).to_be_checked()
    # Python has the confirmation by now.
    page.wait_for_timeout(500)
    page.get_by_text("fewer").click()
    expect(echo).to_have_text("shown=one")
    expect(_tile(page, "limited-shown", "one")).to_be_checked()
    page.wait_for_timeout(500)
    page.get_by_text("fewer").click()
    expect(_tile(page, "limited-shown", "three")).to_be_attached()
    page.wait_for_timeout(500)
    expect(echo).to_have_text("shown=one")
    expect(_tile(page, "limited-shown", "one")).to_be_checked()


def test_what_the_user_picked_stays_when_the_set_value_is_refused(page: Page):
    echo = page.get_by_test_id("limited-shown")
    page.get_by_role("button", name="set limited").click()
    expect(_tile(page, "limited-shown", "three")).to_be_checked()
    _pick(page, "limited-shown", "two")
    expect(echo).to_have_text("shown=two")
    page.get_by_text("fewer").click()
    expect(_tile(page, "limited-shown", "three")).to_have_count(0)
    page.wait_for_timeout(500)
    expect(echo).to_have_text("shown=two")
    expect(_tile(page, "limited-shown", "two")).to_be_checked()


def test_a_set_slide_survives_a_run_with_an_error(page: Page):
    echo = page.get_by_test_id("slides")
    slides = page.locator(".st-key-slides input")
    page.get_by_role("button", name="set slide").click()
    expect(echo).to_have_text("slide=2")
    expect(slides.nth(2)).to_be_checked()
    page.wait_for_timeout(500)
    broken = page.get_by_text("broken", exact=True)
    broken.click()
    expect(slides).to_have_count(0)
    broken.click()
    expect(echo).to_have_text("slide=2")
    expect(slides.nth(2)).to_be_checked()
