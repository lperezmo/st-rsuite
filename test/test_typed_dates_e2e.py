"""e2e tests for dates and times typed into a field.

RSuite reports every keystroke. An incomplete date must stay in the field and
not reach Python, where the year 202 is an error and an empty segment is None.
"""

from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from e2e_utils import StreamlitRunner

pytestmark = pytest.mark.browser

FIXTURE_APP = Path(__file__).parent / "typed_dates_e2e_app.py"


@pytest.fixture(autouse=True, scope="module")
def streamlit_app():
    with StreamlitRunner(FIXTURE_APP) as runner:
        yield runner


@pytest.fixture(autouse=True)
def go_to_app(page: Page, streamlit_app: StreamlitRunner):
    page.goto(streamlit_app.server_url)
    expect(page.get_by_test_id("echo-time_range_picker")).to_be_attached(timeout=60000)
    expect(page.locator(".st-key-time_range_picker input")).to_be_visible()


def _focus(page: Page, key: str) -> None:
    # RSuite selects the segment under the pointer a moment after the click.
    page.locator(f".st-key-{key} input").click(position={"x": 14, "y": 14})
    page.wait_for_timeout(150)


@pytest.mark.parametrize(
    ("key", "before", "after"),
    [
        ("fed", "2026-06-15", "2027-06-15"),
        ("date_input", "2026-06-15", "2027-06-15"),
        ("date_range_input", "2026-06-15|2028-06-20", "2027-06-15|2028-06-20"),
        ("date_picker", "2026-06-15", "2027-06-15"),
        ("date_range_picker", "2026-06-15|2028-06-20", "2027-06-15|2028-06-20"),
    ],
)
def test_year_reaches_python_once_it_is_complete(
    page: Page, key: str, before: str, after: str
):
    field = page.locator(f".st-key-{key} input")
    echo = page.get_by_test_id(f"echo-{key}")
    _focus(page, key)
    for typed, digit in (("0002", "2"), ("0020", "0"), ("0202", "2")):
        page.keyboard.type(digit)
        page.wait_for_timeout(500)
        expect(field).to_have_value(before.replace("2026", typed).replace("|", " ~ "))
        expect(echo).to_have_text(f"{before} changes=0")
    page.keyboard.type("7")
    expect(echo).to_have_text(f"{after} changes=1")
    page.wait_for_timeout(700)
    expect(field).to_have_value(after.replace("|", " ~ "))
    expect(echo).to_have_text(f"{after} changes=1")


@pytest.mark.parametrize(
    ("key", "before"),
    [
        ("date_input", "2026-06-15"),
        ("date_range_input", "2026-06-15|2028-06-20"),
        ("date_picker", "2026-06-15"),
        ("date_range_picker", "2026-06-15|2028-06-20"),
        ("time_picker", "09:30:00"),
        ("time_range_picker", "09:30:00|17:00:00"),
    ],
)
def test_emptied_segment_does_not_reach_python(page: Page, key: str, before: str):
    field = page.locator(f".st-key-{key} input")
    shown = field.input_value()
    _focus(page, key)
    page.keyboard.press("Backspace")
    expect(field).not_to_have_value(shown)
    page.wait_for_timeout(700)
    expect(page.get_by_test_id(f"echo-{key}")).to_have_text(f"{before} changes=0")


def test_clearing_every_segment_returns_none(page: Page):
    _focus(page, "date_input")
    for _ in range(3):
        page.keyboard.press("Backspace")
        page.wait_for_timeout(100)
        page.keyboard.press("ArrowRight")
        page.wait_for_timeout(100)
    expect(page.get_by_test_id("echo-date_input")).to_have_text("None changes=1")


@pytest.mark.parametrize(
    ("key", "shown"),
    [
        ("date_input", "2027-01-05"),
        ("date_range_input", "2027-01-05 ~ 2029-01-09"),
        ("date_picker", "2027-01-05"),
        ("date_range_picker", "2027-01-05 ~ 2029-01-09"),
        ("time_picker", "10:45"),
        ("time_range_picker", "10:45 ~ 18:15"),
    ],
)
def test_value_set_by_the_app_replaces_incomplete_text(
    page: Page, key: str, shown: str
):
    field = page.locator(f".st-key-{key} input")
    _focus(page, key)
    page.keyboard.press("Backspace")
    page.wait_for_timeout(500)
    page.get_by_role("button", name="set all").click()
    expect(field).to_have_value(shown)
