"""A component the browser mounts again shows the value it has in Python."""

from pathlib import Path

import pytest
from playwright.sync_api import Locator, Page, expect

from e2e_utils import StreamlitRunner

pytestmark = pytest.mark.browser

FIXTURE_APP = Path(__file__).parent / "remount_e2e_app.py"

# With what they show once the user picked "two".
POPUPS = {
    "cascader": ["two"],
    "check_picker": ["one,two"],
    "check_tree_picker": ["one,two"],
    "select_picker": ["two"],
    "tag_picker": ["one,two", ""],
    "tree_picker": ["two"],
}
DATES = (
    "date_input",
    "date_picker",
    "date_range_input",
    "date_range_picker",
    "time_picker",
    "time_range_picker",
)
OTHERS = ("carousel", "check_tree", "multi_cascade_tree", "pin_input", "radio_tile")


@pytest.fixture(autouse=True, scope="module")
def streamlit_app():
    with StreamlitRunner(FIXTURE_APP) as runner:
        yield runner


def _button(page: Page, name: str) -> Locator:
    return page.get_by_role("button", name=name, exact=True)


def _open(page: Page, app: StreamlitRunner, how: str, **params: str):
    query = "&".join(f"{name}={value}" for name, value in params.items())
    page.goto(f"{app.server_url}/?how={how}&{query}")
    expect(_button(page, "rerun")).to_be_visible(timeout=60000)
    if how == "expander":
        page.get_by_test_id("stExpander").locator("summary").click()
    elif how.startswith("popover") or how in ("dialog", "value"):
        _open_popover(page)
    expect(_inputs(page).first).to_be_attached()


def _open_popover(page: Page):
    page.get_by_role("button", name="open").first.click()
    expect(_inputs(page).first).to_be_attached()


def _close_popover(page: Page):
    # The first one may only close the popup of a picker.
    for _ in range(2):
        page.keyboard.press("Escape")
        page.wait_for_timeout(300)


def _inputs(page: Page) -> Locator:
    return page.locator(".react-root").last.locator("input")


def _screen(page: Page) -> list:
    """What the inputs of the component show, whichever it is."""
    return _inputs(page).evaluate_all(
        """inputs => inputs.map(input =>
            ["radio", "checkbox"].includes(input.type) ? input.checked : input.value
        )"""
    )


def _value(page: Page, echo: str = "echo") -> str:
    return page.get_by_test_id(echo).last.inner_text()


def _pick(page: Page, component: str = "radio_tile"):
    root = page.locator(".react-root").last
    if component in POPUPS:
        # A corner, away from the tags and the clear button.
        root.get_by_role("combobox").first.click(position={"x": 8, "y": 8}, force=True)
        # Not with the mouse: Streamlit 1.59 and 1.60 take that for a click outside
        # the popover, and close it before some pickers see the click.
        option = page.locator(".rs-picker-popup").get_by_text("two", exact=True)
        option.evaluate("option => option.click()")
    elif component in DATES:
        root.locator("input.rs-input").click()
        page.keyboard.press("ArrowUp")
    elif component == "pin_input":
        root.locator("input.rs-input").nth(1).click()
        page.keyboard.type("2")
    else:
        _inputs(page).nth(1).evaluate("input => input.click()")


def _pick_and_wait(page: Page, component: str = "radio_tile", echo: str = "echo"):
    """Returns what is on screen and in Python after the user selected."""
    screen, value = _screen(page), _value(page, echo)
    _pick(page, component)
    expect(page.get_by_test_id(echo).last).not_to_have_text(value)
    # Reruns for what is typed come one by one.
    page.wait_for_timeout(500)
    # The popover may have closed with the popup of a picker.
    picked = POPUPS.get(component) or _screen(page), _value(page, echo)
    assert picked[0] != screen
    assert picked[1].endswith("changes=1")
    return picked


def _shows(page: Page, picked, echo: str = "echo"):
    expect(_inputs(page).first).to_be_attached()
    page.wait_for_timeout(700)
    assert (_screen(page), _value(page, echo)) == picked


@pytest.mark.parametrize("component", sorted((*POPUPS, *DATES, *OTHERS)))
def test_a_popover_opened_again_shows_what_python_has(
    page: Page, streamlit_app: StreamlitRunner, component: str
):
    _open(page, streamlit_app, "popover", component=component)
    picked = _pick_and_wait(page, component)
    runs = _value(page, "runs")
    _close_popover(page)
    _open_popover(page)
    _shows(page, picked)
    # Nothing was sent for it.
    assert _value(page, "runs") == runs


@pytest.mark.parametrize("given", ["key", "nokey"])
@pytest.mark.parametrize(
    "how", ["popover", "dialog", "moved", "error", "tabs", "expander"]
)
def test_every_way_of_mounting_it_again(
    page: Page, streamlit_app: StreamlitRunner, how: str, given: str
):
    _open(page, streamlit_app, how, **{given: "1"})
    echo = "inner" if how in ("dialog", "error") else "echo"
    picked = _pick_and_wait(page, echo=echo)
    if how == "popover":
        _close_popover(page)
        _open_popover(page)
    elif how == "dialog":
        page.get_by_role("dialog").get_by_role("button", name="Close").click()
        expect(_inputs(page)).to_have_count(0)
        _open_popover(page)
    elif how == "moved":
        page.get_by_text("move").click()
    elif how == "error":
        page.get_by_text("fail", exact=True).click()
        expect(_inputs(page)).to_have_count(0)
        page.get_by_text("fail", exact=True).click()
    elif how == "tabs":
        page.get_by_role("tab", name="second").click()
        page.wait_for_timeout(300)
        page.get_by_role("tab", name="first").click()
    else:
        for _ in range(2):
            page.get_by_test_id("stExpander").locator("summary").click()
            page.wait_for_timeout(500)
    _shows(page, picked, echo)
    # An app that loops over its session state does not find a key of ours.
    assert "RSUITE" not in _value(page, "keys")


@pytest.mark.parametrize("given", ["key", "nokey"])
def test_it_starts_over_when_python_does(
    page: Page, streamlit_app: StreamlitRunner, given: str
):
    _open(page, streamlit_app, "gone", **{given: "1"})
    first = _screen(page)
    _pick_and_wait(page)
    page.get_by_text("hide").click()
    expect(_inputs(page)).to_have_count(0)
    page.get_by_text("hide").click()
    _shows(page, (first, "value=one changes=1"))
    _pick(page)
    expect(page.get_by_test_id("echo")).to_have_text("value=two changes=2")
    page.reload()
    expect(_inputs(page).first).to_be_attached(timeout=60000)
    _shows(page, (first, "value=one changes=0"))


@pytest.mark.parametrize("given", ["key", "nokey"])
def test_an_unsent_form_keeps_what_the_user_picked(
    page: Page, streamlit_app: StreamlitRunner, given: str
):
    _open(page, streamlit_app, "popover form", **{given: "1"})
    _pick(page)
    two = [False, True, False]
    assert _screen(page) == two
    _close_popover(page)
    _button(page, "rerun").click()
    page.wait_for_timeout(500)
    _open_popover(page)
    _shows(page, (two, "value=one changes=0"))
    _close_popover(page)
    _button(page, "submit").click()
    expect(page.get_by_test_id("echo")).to_have_text("value=two changes=1")
    _open_popover(page)
    _shows(page, (two, "value=two changes=1"))


@pytest.mark.parametrize("component", ["select_picker", "check_picker", "date_picker"])
def test_a_cleared_component_stays_empty(
    page: Page, streamlit_app: StreamlitRunner, component: str
):
    _open(page, streamlit_app, "popover", component=component)
    value = _value(page)
    page.locator(".react-root").last.get_by_label("Clear").click(force=True)
    expect(page.get_by_test_id("echo")).not_to_have_text(value)
    picked = _screen(page), _value(page)
    assert picked[0] == [""]
    assert picked[1].split()[0] in ("value=None", "value=[]")
    _close_popover(page)
    _open_popover(page)
    _shows(page, picked)


def test_a_created_tag_is_shown_again(page: Page, streamlit_app: StreamlitRunner):
    _open(page, streamlit_app, "moved", component="tag_picker", creatable="1")
    tags = page.locator(".react-root .rs-tag")
    page.locator(".react-root").get_by_role("combobox").first.click(
        position={"x": 8, "y": 8}, force=True
    )
    for name in ("four", "five"):
        page.keyboard.type(name)
        page.locator(".rs-picker-popup").get_by_text(name).click()
        expect(tags.last).to_have_text(name)
        page.wait_for_timeout(500)
    expect(tags).to_have_text(["one", "four", "five"])
    value = _value(page)
    assert "'one', 'four', 'five'" in value
    page.keyboard.press("Escape")
    page.get_by_text("move").click()
    expect(tags).to_have_text(["one", "four", "five"])
    assert _value(page) == value
    page.get_by_text("more").click()
    expect(page.get_by_test_id("runs")).to_have_text("5")
    page.wait_for_timeout(300)
    expect(tags).to_have_text(["one", "four", "five"])


def test_a_pick_the_app_undoes(page: Page, streamlit_app: StreamlitRunner):
    _open(page, streamlit_app, "popover", undo="1")
    _pick(page)
    expect(page.get_by_test_id("echo")).to_have_text("value=one changes=1")
    _close_popover(page)
    _open_popover(page)
    _shows(page, ([True, False, False], "value=one changes=1"))


def test_a_cleared_session_state(page: Page, streamlit_app: StreamlitRunner):
    _open(page, streamlit_app, "popover")
    _pick_and_wait(page)
    _close_popover(page)
    _button(page, "clear").click()
    expect(page.get_by_test_id("echo")).to_have_text("value=one changes=0")
    # The browser still has the value, and sends it with the next run.
    _button(page, "rerun").click()
    expect(page.get_by_test_id("echo")).to_have_text("value=two changes=1")
    _open_popover(page)
    _shows(page, ([False, True, False], "value=two changes=1"))
    _close_popover(page)
    _button(page, "set three").click()
    expect(page.get_by_test_id("echo")).to_have_text("value=three changes=1")
    _open_popover(page)
    expect(_inputs(page).nth(2)).to_be_checked()
    page.wait_for_timeout(500)
    _close_popover(page)
    _button(page, "clear").click()
    expect(page.get_by_test_id("echo")).to_have_text("value=one changes=0")
    _button(page, "rerun").click()
    expect(page.get_by_test_id("echo")).to_have_text("value=three changes=1")
    _open_popover(page)
    _shows(page, ([False, False, True], "value=three changes=1"))


def test_an_unsent_pick_after_set_value(page: Page, streamlit_app: StreamlitRunner):
    _open(page, streamlit_app, "popover form")
    _pick(page)
    _close_popover(page)
    _button(page, "submit").click()
    expect(page.get_by_test_id("echo")).to_have_text("value=two changes=1")
    _button(page, "set three").click()
    expect(page.get_by_test_id("echo")).to_have_text("value=three changes=1")
    _open_popover(page)
    expect(_inputs(page).nth(2)).to_be_checked()
    _inputs(page).nth(0).evaluate("input => input.click()")
    _close_popover(page)
    _button(page, "rerun").click()
    page.wait_for_timeout(500)
    _open_popover(page)
    _shows(page, ([True, False, False], "value=three changes=1"))
    _close_popover(page)
    _button(page, "submit").click()
    expect(page.get_by_test_id("echo")).to_have_text("value=one changes=2")


def test_twins_without_a_key_keep_apart(page: Page, streamlit_app: StreamlitRunner):
    _open(page, streamlit_app, "twins")
    main = page.get_by_test_id("stMain").locator(".react-root").first
    sidebar = page.get_by_test_id("stSidebar").locator(".react-root")

    def pick(root: Locator, number: int):
        root.locator("input").nth(number).evaluate("input => input.click()")

    def are(where: dict[str, int]):
        for name, number in where.items():
            expect(page.get_by_test_id(name)).to_have_text(
                ("one", "two", "three")[number]
            )
        page.wait_for_timeout(300)
        roots = {"main": main, "sidebar": sidebar}
        for name, number in where.items():
            expect(roots[name].locator("input").nth(number)).to_be_checked()

    pick(main, 1)
    are({"main": 1, "sidebar": 0})
    pick(sidebar, 2)
    are({"main": 1, "sidebar": 2})
    _button(page, "rerun").click()
    page.wait_for_timeout(500)
    are({"main": 1, "sidebar": 2})
    page.get_by_text("hide").click()
    expect(page.get_by_test_id("main")).to_have_count(0)
    are({"sidebar": 2})
    page.get_by_text("hide").click()
    are({"main": 0, "sidebar": 2})
    # Two in the same place are still an error.
    page.get_by_text("one more").click()
    expect(page.get_by_test_id("stException")).to_contain_text("DuplicateElementId")


def test_a_popover_closed_right_after_a_pick(
    page: Page, streamlit_app: StreamlitRunner
):
    _open(page, streamlit_app, "popover")
    _pick(page)
    page.keyboard.press("Escape")
    _open_popover(page)
    expect(page.get_by_test_id("echo")).to_have_text("value=two changes=1")
    _shows(page, ([False, True, False], "value=two changes=1"))


def test_value_and_set_value_still_count(page: Page, streamlit_app: StreamlitRunner):
    _open(page, streamlit_app, "value")
    picked = _pick_and_wait(page)
    _close_popover(page)
    _open_popover(page)
    _shows(page, picked)
    # A changed value= is shown, as it is without a remount.
    page.get_by_text("other").click()
    expect(_inputs(page).nth(2)).to_be_checked()
    assert _value(page) == picked[1]
    _close_popover(page)
    _open_popover(page)
    _shows(page, picked)
    _close_popover(page)
    _button(page, "set three").click()
    expect(page.get_by_test_id("echo")).to_have_text("value=three changes=1")
    _open_popover(page)
    _shows(page, ([False, False, True], "value=three changes=1"))
    _inputs(page).nth(0).evaluate("input => input.click()")
    expect(page.get_by_test_id("echo")).to_have_text("value=one changes=2")
    _close_popover(page)
    _open_popover(page)
    _shows(page, ([True, False, False], "value=one changes=2"))
