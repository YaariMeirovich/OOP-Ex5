"""The bar on top of the light look: the account card, the small covers in the list of courses, and room for every width."""
import os

import pytest
from playwright.sync_api import expect

from .conftest import COURSE, open_lecture, sideways

pytestmark = pytest.mark.skipif(os.getenv("TEST_THEME", "light") != "light", reason="The other looks keep the bar at the side")


def test_the_account_card_opens_closes_and_signs_out(people):
    page = people("student@example.com", hebrew=True)
    key, card = page.locator("#account-button"), page.locator("#account-card")
    expect(card).to_be_hidden()
    key.click()
    expect(card).to_be_visible()
    expect(key).to_have_attribute("aria-expanded", "true")
    expect(card.locator("strong")).to_have_text("Noa Student")
    expect(card.locator(".account-role")).to_have_text("סטודנט")
    page.keyboard.press("Escape")
    expect(card).to_be_hidden()
    expect(key).to_be_focused()
    key.click()
    page.click("#notification-button")  # one list at a time
    expect(card).to_be_hidden()
    expect(page.locator("#notification-panel")).to_be_visible()
    key.click()
    expect(page.locator("#notification-panel")).to_be_hidden()
    page.click("#logout-btn")
    expect(page.locator("#login-section")).to_be_visible()
    expect(key).to_be_hidden()


def test_the_list_of_courses_has_the_covers_of_the_shelf(people):
    page = people("lecturer@example.com")
    page.click("#nav-home")
    row = page.locator(f'#side-course-list [data-course-id="{COURSE}"]')
    expect(row).to_have_attribute("data-cover", page.get_attribute(f'.course-card[data-course-id="{COURSE}"]', "data-cover"))


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
@pytest.mark.parametrize("who", ["lecturer", "student"])
def test_everything_in_the_bar_fits_every_width(classroom, people, hebrew, who):
    page = classroom.lecturer if who == "lecturer" else people("student@example.com")
    page.emulate_media(reduced_motion="reduce")  # the places are measured, not the way to them
    if hebrew:
        page.evaluate("SC_I18N.toggle()")
    places = {"home": lambda: page.evaluate("goHome()"), "course": lambda: page.evaluate("id => openCourseView(id)", COURSE),
              "lecture": lambda: open_lecture(page, classroom.id)}
    for place, go in places.items():
        go()
        for width in (320, 375, 641, 768, 1023, 1024, 1180, 1300, 1600):
            page.set_viewport_size({"width": width, "height": 800})
            page.click("#account-button")
            assert sideways(page) <= 0, (place, width)
            wrong = page.evaluate("""() => {
              const seen = [...document.querySelectorAll('.topbar .brand, #nav-home, .topbar-right > * > button, .topbar-right > button, .lecture-head > *')]
                .filter(node => node.checkVisibility()).map(node => [node.id || node.className, node.getBoundingClientRect()]);
              const card = document.querySelector('#account-card').getBoundingClientRect();
              const out = seen.concat([['card', card]]).filter(([, box]) => box.left < 0 || box.right > innerWidth + .5).map(([name]) => name);
              seen.forEach(([a, x], i) => seen.slice(i + 1).forEach(([b, y]) => {
                if (Math.min(x.right, y.right) - Math.max(x.left, y.left) > 1 && Math.min(x.bottom, y.bottom) - Math.max(x.top, y.top) > 1) out.push(`${a} on ${b}`); }));
              const over = document.elementFromPoint(card.left + card.width / 2, card.top + 30);
              if (!over?.closest('#account-card')) out.push('the card is under something');
              return out; }""")
            assert wrong == [], (place, width)
            page.keyboard.press("Escape")


def test_no_window_stays_over_the_sign_in_after_the_session_ended(people):
    page = people("lecturer@example.com")
    page.evaluate("ask({title: 'New course', label: 'Course name', submit: 'Create course', save: async () => {}})")
    page.evaluate("void sure('Remove this course?', 'Remove', {danger: true})")
    page.context.clear_cookies()
    page.evaluate("void loadNotifications()")
    expect(page.locator("#login-msg")).to_contain_text("Your session ended")
    expect(page.locator("#sure-overlay")).to_be_hidden()
    expect(page.locator("#ask-overlay")).to_be_hidden()
    expect(page.locator("#email-input")).to_be_focused()
