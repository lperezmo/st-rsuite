"""e2e test for the declarative date constraints (PR 3).

Opens a constrained date_picker's calendar and asserts that min/max bounds,
explicitly disabled dates, and disabled weekdays render as non-selectable
cells, while an in-range weekday stays selectable.
"""

import re
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from e2e_utils import StreamlitRunner

pytestmark = pytest.mark.browser

ROOT_DIRECTORY = Path(__file__).parent.parent.absolute()
FIXTURE_APP = ROOT_DIRECTORY / "test" / "date_constraints_e2e_app.py"

DISABLED = re.compile(r"rs-calendar-table-cell-disabled")


@pytest.fixture(autouse=True, scope="module")
def streamlit_app():
    with StreamlitRunner(FIXTURE_APP) as runner:
        yield runner


@pytest.fixture(autouse=True, scope="function")
def go_to_app(page: Page, streamlit_app: StreamlitRunner):
    page.goto(streamlit_app.server_url)
    expect(page.get_by_test_id("echo-dp")).to_contain_text("2026-06-22", timeout=60000)
    expect(page.get_by_test_id("echo-month")).to_be_attached()


def _open_calendar(page: Page):
    # RSuite v6 DatePicker renders an input (aria-haspopup="dialog"); clicking it
    # opens the calendar overlay (portaled to document.body, no shadow DOM).
    page.locator(".st-key-constrained_dp .rs-input").click()
    expect(page.locator(".rs-calendar-table").first).to_be_visible()


def _cell(page: Page, day: int):
    # Same-month day cell only (adjacent-month cells repeat day numbers). The day
    # number lives in a nested .rs-calendar-table-cell-day span, matched exactly.
    return page.locator(
        ".rs-calendar-table-cell:not(.rs-calendar-table-cell-un-same-month)"
    ).filter(has=page.get_by_text(str(day), exact=True))


def test_in_range_weekday_is_enabled(page: Page):
    _open_calendar(page)
    expect(_cell(page, 22)).not_to_have_class(DISABLED)  # Mon 2026-06-22, the value
    expect(_cell(page, 19)).not_to_have_class(DISABLED)  # Fri, in range


def test_out_of_range_dates_are_disabled(page: Page):
    _open_calendar(page)
    expect(_cell(page, 10)).to_have_class(DISABLED)  # before min 2026-06-15


def test_explicitly_disabled_date_is_disabled(page: Page):
    _open_calendar(page)
    expect(_cell(page, 24)).to_have_class(DISABLED)  # in disabled_dates


def test_disabled_weekdays_are_disabled(page: Page):
    _open_calendar(page)
    expect(_cell(page, 20)).to_have_class(DISABLED)  # Saturday
    expect(_cell(page, 21)).to_have_class(DISABLED)  # Sunday


def _type(page: Page, key: str, *, segment: int, text: str) -> None:
    """Type into one segment (year, month, day, ...) of a date field."""
    # RSuite moves the selection after each event, so let it settle.
    page.locator(f".st-key-{key} input").click(position={"x": 14, "y": 14})
    page.wait_for_timeout(150)
    for _ in range(segment):
        page.keyboard.press("ArrowRight")
        page.wait_for_timeout(100)
    page.keyboard.type(text, delay=80)


@pytest.mark.parametrize(
    "day",
    ["28", "24", "20"],
    ids=["after max_date", "in disabled_dates", "on a disabled weekday"],
)
def test_typed_date_outside_the_limits_is_not_returned(page: Page, day: str):
    field = page.locator(".st-key-constrained_dp input")
    _type(page, "constrained_dp", segment=2, text=day)
    expect(field).to_have_value(f"2026-06-{day}")
    expect(field).to_have_attribute("aria-invalid", "true")
    page.wait_for_timeout(1000)
    expect(page.get_by_test_id("echo-dp")).to_have_text("dp=2026-06-22")

    _type(page, "constrained_dp", segment=2, text="19")
    expect(page.get_by_test_id("echo-dp")).to_have_text("dp=2026-06-19")


def test_typed_range_outside_the_limits_is_not_returned(page: Page):
    field = page.locator(".st-key-constrained_drp input")
    echo = page.get_by_test_id("echo-drp")
    _type(page, "constrained_drp", segment=5, text="28")
    expect(field).to_have_value("2026-06-16 ~ 2026-06-28")
    page.wait_for_timeout(1000)
    expect(echo).to_have_text("drp=2026-06-16..2026-06-18")

    # An end before the start is the other error the field reports.
    _type(page, "constrained_drp", segment=5, text="15")
    expect(field).to_have_value("2026-06-16 ~ 2026-06-15")
    page.wait_for_timeout(1000)
    expect(echo).to_have_text("drp=2026-06-16..2026-06-18")

    _type(page, "constrained_drp", segment=5, text="25")
    expect(echo).to_have_text("drp=2026-06-16..2026-06-25")


def test_typed_month_is_returned_when_part_of_it_is_allowed(page: Page):
    echo = page.get_by_test_id("echo-month")
    _type(page, "month_dp", segment=1, text="5")
    page.wait_for_timeout(1000)
    expect(echo).to_have_text("month=2026-07-01")
    _type(page, "month_dp", segment=1, text="6")
    expect(echo).to_have_text("month=2026-06-01")


def test_typed_month_range_follows_the_same_rule(page: Page):
    echo = page.get_by_test_id("echo-months")
    _type(page, "month_drp", segment=1, text="5")
    page.wait_for_timeout(1000)
    expect(echo).to_have_text("months=2026-07-01..2026-08-01")
    _type(page, "month_drp", segment=1, text="6")
    expect(echo).to_have_text("months=2026-06-01..2026-08-01")


def test_one_tap_week_may_end_on_a_disabled_weekday(page: Page):
    page.locator(".st-key-week_drp input").click()
    cells = page.locator(".rs-picker-popup [role=gridcell]")
    cells.filter(has_text="17").first.click()
    expect(page.get_by_test_id("echo-week")).to_have_text("week=2026-06-15..2026-06-21")


def test_value_set_by_the_app_replaces_rejected_text(page: Page):
    field = page.locator(".st-key-app_dp input")
    echo = page.get_by_test_id("echo-app")
    field.click(position={"x": 14, "y": 14})
    page.wait_for_timeout(150)
    page.keyboard.press("ArrowRight")
    page.wait_for_timeout(100)
    page.keyboard.press("ArrowDown")
    expect(echo).to_have_text("app=2026-05-15")
    page.keyboard.type("7")
    expect(field).to_have_value("2026-07-15")
    page.wait_for_timeout(700)
    expect(echo).to_have_text("app=2026-05-15")

    page.get_by_role("button", name="set May 15").click()
    expect(field).to_have_value("2026-05-15")
    expect(field).not_to_have_attribute("aria-invalid", "true")
    expect(echo).to_have_text("app=2026-05-15")
