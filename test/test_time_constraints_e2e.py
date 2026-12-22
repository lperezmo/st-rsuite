"""e2e test for time constraints (PR 4).

Opens a business-hours time_picker and asserts the hour column hides hours
outside the [min_hour, max_hour] window while keeping in-window hours, with a
24-hour and with a 12-hour clock.
"""

from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from e2e_utils import StreamlitRunner

pytestmark = pytest.mark.browser

ROOT_DIRECTORY = Path(__file__).parent.parent.absolute()
FIXTURE_APP = ROOT_DIRECTORY / "test" / "time_constraints_e2e_app.py"


@pytest.fixture(autouse=True, scope="module")
def streamlit_app():
    with StreamlitRunner(FIXTURE_APP) as runner:
        yield runner


@pytest.fixture(autouse=True, scope="function")
def go_to_app(page: Page, streamlit_app: StreamlitRunner):
    page.goto(streamlit_app.server_url)
    expect(page.get_by_test_id("echo-tp")).to_contain_text("09:00", timeout=60000)
    expect(page.get_by_test_id("echo-trp12")).to_be_attached()


def _hours_column(page: Page):
    page.locator(".st-key-business_tp .rs-input").click()
    expect(page.locator(".rs-calendar-time-dropdown-column").first).to_be_visible()
    # The first dropdown column is hours; minutes follow in later columns.
    return page.locator(".rs-calendar-time-dropdown-column").first


def test_in_window_hours_present(page: Page):
    hours = _hours_column(page)
    expect(hours.get_by_text("09", exact=True)).to_be_visible()
    expect(hours.get_by_text("17", exact=True)).to_be_visible()


def test_out_of_window_hours_hidden(page: Page):
    hours = _hours_column(page)
    expect(hours.get_by_text("07", exact=True)).to_have_count(0)  # before min_hour
    expect(hours.get_by_text("20", exact=True)).to_have_count(0)  # after max_hour


def _open(page: Page, key: str) -> None:
    page.locator(f".st-key-{key} .rs-input").click()
    expect(page.locator(".rs-calendar-time-dropdown-column").first).to_be_visible()


def _hours(page: Page, panel: int = 0) -> list[str]:
    column = page.locator("[data-type=hours]").nth(panel)
    return column.get_by_role("option").all_inner_texts()


def _click(page: Page, name: str, panel: int = 0) -> None:
    page.get_by_role("option", name=name, exact=True).nth(panel).click()


def test_meridiem_hours_follow_am_and_pm(page: Page):
    """The hour column offers what the selected half of the day allows."""
    _open(page, "meridiem_tp")
    assert _hours(page) == ["09", "10", "11"]

    _click(page, "PM")
    expect(page.get_by_role("option", name="3 hours", exact=True)).to_be_visible()
    assert _hours(page) == ["12", "01", "02", "03", "04", "05"]
    # 9 AM became 9 PM, which is outside the window.
    ok = page.get_by_role("button", name="OK")
    expect(ok).to_be_disabled()

    _click(page, "3 hours")
    ok.click()
    expect(page.get_by_test_id("echo-tp12")).to_have_text("tp12=15:00:00")


def test_meridiem_range_offers_afternoon_hours(page: Page):
    _open(page, "meridiem_trp")
    for panel in (0, 1):
        assert _hours(page, panel) == ["01", "02", "03", "04", "05"]

    ok = page.get_by_role("button", name="OK")
    _click(page, "AM", 0)
    expect(ok).to_be_disabled()
    _click(page, "PM", 0)
    _click(page, "2 hours", 0)
    _click(page, "4 hours", 1)
    ok.click()
    expect(page.get_by_test_id("echo-trp12")).to_have_text(
        "trp12=['14:00:00', '16:00:00']"
    )


def test_typed_hour_outside_the_window_is_not_returned(page: Page):
    field = page.locator(".st-key-business_tp input")
    echo = page.get_by_test_id("echo-tp")
    field.click()
    page.keyboard.press("Control+Home")
    page.keyboard.type("20", delay=60)
    expect(field).to_have_value("20:00")
    expect(field).to_have_attribute("aria-invalid", "true")
    page.wait_for_timeout(1000)
    expect(echo).to_have_text("tp=09:00:00")


def test_typing_into_an_empty_range(page: Page):
    """RSuite reports a range whose other end is still undefined."""
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    field = page.locator(".st-key-empty_trp input")
    echo = page.get_by_test_id("echo-empty")
    field.click(position={"x": 14, "y": 14})
    page.wait_for_timeout(200)
    page.keyboard.type("1030", delay=130)
    expect(field).to_have_value("10:30 ~ HH:mm")
    # The full start moved the cursor on to the end.
    page.keyboard.type("1130", delay=130)
    expect(field).to_have_value("10:30 ~ 11:30")
    expect(echo).to_have_text("empty=['10:30:00', '11:30:00']")
    assert errors == []
