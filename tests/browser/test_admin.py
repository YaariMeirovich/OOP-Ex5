"""The admin portal as the administrator meets it: a code by email, one institution and its people, and a restart.

The mail service is a stand-in, every person is made up, and every test has its own empty database."""
import csv
import re
from pathlib import Path

import pytest
from playwright.sync_api import expect

from .conftest import sideways
from .test_email_codes import MailSite

ADMIN = "admin@smartclass.example.org"
DANA, NOA, OMER = "dana@ariel.example.org", "noa@ariel.example.org", "omer@ariel.example.org"
FILE = "email,role,name\nnew.one@ariel.example.org,student,יעל ברק\nnew.two@ariel.example.org,lecturer,Tom Gal\nbroken,student,X\n"
WIDE, PHONE = {"width": 1366, "height": 768}, {"width": 390, "height": 844}


@pytest.fixture
def site():
    running = MailSite(SUPER_ADMIN_EMAIL=ADMIN, SUPER_ADMIN_NAME="Yael", EMAIL_DAILY_LIMIT="100")
    running.sent = {}
    yield running
    running.stop()


@pytest.fixture
def visit(chromium, site):
    contexts, problems = [], []

    def make(size=WIDE):
        context = chromium.new_context(viewport=size, locale="en-US", accept_downloads=True)
        contexts.append(context)
        context.route(lambda url: not url.startswith((site.url, "data:", "blob:")), lambda route: route.abort())
        page = context.new_page()
        page.set_default_timeout(10_000)
        page.on("pageerror", lambda error: problems.append(str(error)))
        page.on("dialog", lambda dialog: (problems.append(dialog.message), dialog.accept()))
        site.pages.append(page)
        page.goto(site.url)
        return page
    yield make
    for context in contexts:
        context.close()
    assert not problems


def enter(site, page, email, works=True):
    """The ordinary sign-in page, for everybody."""
    site.passed += 61  # the wait between two codes
    Path(site.data, "later.txt").write_text(str(site.passed))
    already = len([mail for mail in site.mails() if mail["to"] == [{"email": email}]])
    page.fill("#email-input", email)
    page.click("#otp-request")
    expect(page.locator("#otp-input")).to_be_focused()
    page.fill("#otp-input", site.code(email, already + 1) if works else "00000000")
    page.press("#otp-input", "Enter")


def press(page, name, exact=True):
    page.get_by_role("button", name=name, exact=exact).click()


def add_user(page, name, email, role="Student"):
    page.fill("#field-name", name)
    page.fill("#field-email", email)
    page.locator(".choice label", has_text=role).click()


def row(page, text):
    return page.locator("tbody tr", has_text=text)


def test_the_whole_story_of_an_administrator(site, visit, tmp_path):
    page = visit()
    enter(site, page, ADMIN)
    page.wait_for_url("**/admin")
    expect(page.locator("h1")).to_have_text("Welcome, Yael")
    expect(page.locator("#workspace")).to_be_hidden()

    press(page.locator(".page-actions"), "Add institution")
    page.fill("#field-name", "Ariel University")
    press(page, "Save")
    row(page, "Ariel University").get_by_role("link").click()
    page.wait_for_url(re.compile(r"/admin/institutions/\d+$"))

    press(page.locator(".page-actions"), "Add user")
    add_user(page, "Dana Cohen", DANA, "Lecturer")
    press(page, "Save")
    press(page.locator(".page-actions"), "Add user")
    add_user(page, "Noa Levi", NOA)
    press(page, "Save and add another")
    expect(page.locator("#field-name")).to_have_value("")
    add_user(page, "Omer Katz", OMER)
    press(page, "Save")
    expect(page.locator("dialog")).to_have_count(0)
    expect(page.locator("tbody tr")).to_have_count(3)

    page.click("[data-tab=lecturer]")
    expect(page.locator("tbody tr")).to_have_count(1)
    page.click("[data-tab=student]")
    expect(page.locator("tbody tr")).to_have_count(2)
    page.fill(".search input", "noa")
    expect(page.locator("tbody tr")).to_have_count(1)
    page.fill(".search input", "nobody like this")
    expect(page.locator("#page")).to_contain_text("No user matches")
    page.fill(".search input", "")
    page.click("[data-tab=all]")
    expect(page.locator("tbody tr")).to_have_count(3)

    row(page, NOA).get_by_role("button", name="Edit").click()
    page.fill("#field-name", "Noa Bar")
    press(page, "Save")
    expect(row(page, NOA)).to_contain_text("Noa Bar")

    learner = visit(PHONE)
    enter(site, learner, NOA)
    expect(learner.locator("#badge-name")).to_have_text("Noa Bar")
    row(page, NOA).get_by_role("button", name="Disable").click()
    expect(page.locator("dialog")).to_contain_text("The user is signed out at once")
    expect(page.locator("dialog").get_by_role("button", name="Cancel")).to_be_focused()
    press(page, "Disable user")
    expect(row(page, NOA)).to_contain_text("Disabled")
    assert learner.request.get(site.url + "/api/auth/me").status == 401
    mails = len(site.mails())
    refused = visit(PHONE)
    enter(site, refused, NOA, works=False)
    expect(refused.locator("#login-msg")).to_contain_text("code")
    assert len(site.mails()) == mails  # no code is sent to a disabled account
    page.select_option(".tools select", "blocked")
    expect(page.locator("tbody tr")).to_have_count(1)
    page.select_option(".tools select", "")
    row(page, NOA).get_by_role("button", name="Reactivate").click()
    press(page, "Reactivate user")
    expect(row(page, NOA)).to_contain_text("Active")

    before = page.request.get(site.url + "/api/admin/overview").json()
    press(page, "Import CSV")
    page.set_input_files("#import-file", {"name": "people.csv", "mimeType": "text/csv", "buffer": FILE.encode()})
    press(page, "Check the file")
    expect(page.locator("dialog")).to_contain_text("Not an email address")
    expect(page.locator("dialog")).to_contain_text("new.one@ariel.example.org")
    assert page.request.get(site.url + "/api/admin/overview").json() == before  # nothing is added yet
    page.locator("dialog footer .btn.main").click()
    expect(page.locator("dialog")).to_have_count(0)
    expect(page.locator("tbody tr")).to_have_count(5)
    with page.expect_download() as download:
        press(page, "Export CSV")
    download.value.save_as(tmp_path / "users.csv")
    with open(tmp_path / "users.csv", encoding="utf-8-sig", newline="") as file:
        assert {line["name"] for line in csv.DictReader(file)} == {"Dana Cohen", "Noa Bar", "Omer Katz", "יעל ברק", "Tom Gal"}

    page.reload()
    expect(page.locator("tbody tr")).to_have_count(5)
    site.stop()
    site.start()
    page.reload()
    expect(page.locator("h1")).to_have_text("Ariel University")
    expect(page.locator("tbody tr")).to_have_count(5)
    page.locator(".side nav a", has_text="Activity Log").click()
    expect(page.locator("tbody")).to_contain_text("User disabled")
    expect(page.locator("tbody")).to_contain_text("Users added: 2")

    page.click("#sign-out")
    page.wait_for_url(site.url + "/")
    assert page.request.get(site.url + "/api/admin/me").status == 401
    enter(site, page, DANA)
    expect(page.locator("#badge-role")).to_have_text("lecturer")
    expect(page.locator("#admin-link")).to_be_hidden()
    page.goto(site.url + "/admin")  # a lecturer who types the address is sent home
    page.wait_for_url(site.url + "/")
    expect(page.locator("#badge-name")).to_have_text("Dana Cohen")
    student = visit(PHONE)
    enter(site, student, "new.one@ariel.example.org")
    expect(student.locator("#badge-name")).to_have_text("יעל ברק")
    expect(student.locator("#badge-role")).to_have_text("student")


@pytest.mark.parametrize("size", [WIDE, PHONE, {"width": 360, "height": 800}, {"width": 768, "height": 1024},
                                  {"width": 1024, "height": 768}])
def test_hebrew_and_every_size(site, visit, size):
    page = visit(size)
    page.click(".login-lang")
    enter(site, page, ADMIN)
    page.wait_for_url("**/admin")
    assert page.get_attribute("html", "dir") == "rtl"
    expect(page.locator("#page")).to_contain_text("עדיין אין מוסדות")
    made = page.request.post(site.url + "/api/admin/institutions", data={"name": "אוניברסיטת אריאל", "short_name": "אריאל"}).json()
    for number in range(3):
        page.request.post(site.url + "/api/admin/users", data={
            "name": f"סטודנט {number}", "email": f"a.rather.long.address.{number}@students.ariel.example.org", "role": "student",
            "institution_id": made["id"]})
    for path in ("", "/institutions", f"/institutions/{made['id']}", "/users", "/activity"):
        page.goto(f"{site.url}/admin{path}")
        expect(page.locator("tbody tr").first).to_be_visible()
        assert sideways(page) <= 0, path
        table = page.locator(".table")
        assert table.evaluate("node => node.scrollWidth - node.clientWidth") <= 1, path
        assert not re.search(r"\b(User|Institution|Status|Edit|Disable)\b", page.inner_text("body")), path
    page.goto(f"{site.url}/admin/users")
    press(page.locator(".page-actions"), "הוספת משתמש")
    expect(page.locator("#field-name")).to_be_focused()
    press(page, "שמירה")
    expect(page.locator(".problem")).to_have_text("מלאו את השדה המסומן")
    box = page.locator("dialog").bounding_box()
    assert box["x"] >= 0 and box["y"] >= 0 and box["y"] + box["height"] <= size["height"] + 1
    page.keyboard.press("Escape")
    expect(page.locator("dialog")).to_have_count(0)


def test_the_administrator_who_also_teaches(site, visit):
    """An address that already is a lecturer: the courses open by a separate button, and the way back needs no new code."""
    site.stop()
    site.env["SUPER_ADMIN_EMAIL"] = "lecturer2@example.com"
    site.start()
    page = visit()
    page.evaluate("localStorage.setItem('smartclass-tour:lecturer2@example.com', 'skipped')")  # it has its own tests
    enter(site, page, "lecturer2@example.com")
    page.wait_for_url("**/admin")
    page.click("#workspace")
    expect(page.locator("#badge-role")).to_have_text("lecturer")
    expect(page.locator(".course-card")).to_have_count(1)
    if page.is_visible("#account-button"):  # the light look keeps it in the card of the account
        page.click("#account-button")
    page.click("#admin-link")
    page.wait_for_url("**/admin")
    expect(page.locator("h1")).to_contain_text("Welcome")


def test_people_from_before_the_portal_get_an_institution_together(site, visit):
    page = visit()
    enter(site, page, ADMIN)
    page.wait_for_url("**/admin")
    page.request.post(site.url + "/api/admin/institutions", data={"name": "Ariel University"})
    count = page.request.get(site.url + "/api/admin/overview").json()["unassigned"]
    assert count > 1
    page.reload()
    page.click(".notice a")
    expect(page.locator("tbody tr")).to_have_count(count)
    expect(page.get_by_role("button", name="Assign to an institution")).to_be_disabled()
    press(page, "Choose everyone on this page")
    expect(page.locator(".chosen")).to_contain_text(f"Users chosen: {count}")
    press(page, "Assign to an institution")
    page.select_option("#field-institution", label="Ariel University")
    press(page, "Save")
    expect(page.locator("#page")).to_contain_text("Everybody belongs to an institution")
    assert page.request.get(site.url + "/api/admin/institutions").json()["items"][0]["people"] == count


def test_a_sign_in_that_ends_loses_nothing(site, visit):
    page = visit()
    enter(site, page, ADMIN)
    page.wait_for_url("**/admin")
    page.request.post(site.url + "/api/admin/institutions", data={"name": "Ariel University"})
    page.goto(site.url)  # whoever is still signed in goes straight to the portal
    page.wait_for_url("**/admin")
    press(page.locator(".page-actions"), "Add user")
    add_user(page, "Noa Levi", NOA)
    cookies = page.context.cookies(site.url + "/api/admin/me")
    page.context.clear_cookies()
    press(page, "Save")
    expect(page.locator(".problem")).to_contain_text("Your sign-in ended")
    expect(page.locator("#field-name")).to_have_value("Noa Levi")
    page.context.add_cookies(cookies)  # signed in again
    press(page, "Save")
    expect(page.locator("#toast")).to_contain_text("The user was added")
    page.context.clear_cookies()
    page.locator(".side nav a", has_text="Users").click()
    page.wait_for_url(site.url + "/")
    expect(page.locator("#login-msg")).to_contain_text("Your session ended")
    page.reload()
    expect(page.locator("#login-msg")).to_have_text("")


def test_enabling_a_person_of_a_disabled_institution_says_the_truth(site, visit):
    page = visit()
    enter(site, page, ADMIN)
    page.wait_for_url("**/admin")
    place = page.request.post(site.url + "/api/admin/institutions", data={"name": "Ariel University"}).json()["id"]
    page.request.post(site.url + "/api/admin/users", data={
        "name": "Noa Levi", "email": NOA, "role": "student", "institution_id": place, "active": False})
    page.request.post(f"{site.url}/api/admin/institutions/{place}/deactivate")
    page.goto(site.url + "/admin/users?tab=unassigned")
    expect(page.locator("[data-tab=disabled] .count")).to_have_text("1")
    page.click("[data-tab=disabled]")
    row(page, NOA).get_by_role("button", name="Reactivate").click()
    press(page, "Reactivate user")
    expect(page.locator("#toast")).to_contain_text("its institution is disabled")


def test_a_lost_connection_and_an_empty_name_in_the_portal(site, visit):
    page = visit()
    enter(site, page, ADMIN)
    page.wait_for_url("**/admin")
    page.request.post(site.url + "/api/admin/institutions", data={"name": "Ariel University"})
    page.goto(site.url + "/admin/institutions/1")
    page.locator("#page").get_by_role("button", name="Add user").first.click()
    add_user(page, "   ", NOA)
    press(page, "Save")
    expect(page.locator("dialog .problem")).to_have_text("Fill in the marked field")
    page.fill("#field-name", "Noa Levi")
    page.route("**/api/admin/institutions/1", lambda route: route.abort())  # saved, but the page cannot read it again
    press(page, "Save")
    expect(row(page, NOA)).to_be_visible()
    page.unroute("**/api/admin/institutions/1")
    page.route("**/api/admin/me", lambda route: route.abort())
    page.reload()
    page.get_by_role("button", name="Try again").wait_for()
    page.locator(".lang-toggle:visible").first.click()
    expect(page.locator(".message strong")).to_contain_text("אין חיבור")
    page.unroute("**/api/admin/me")
    page.locator(".side nav a[href='/admin/users']").click()  # the menu starts the portal again
    expect(row(page, NOA)).to_be_visible()


def test_clearing_a_search_keeps_the_tab_of_disabled_users(site, visit):
    page = visit()
    enter(site, page, ADMIN)
    page.wait_for_url("**/admin")
    place = page.request.post(site.url + "/api/admin/institutions", data={"name": "Ariel University"}).json()["id"]
    page.request.post(site.url + "/api/admin/users", data={
        "name": "Noa Levi", "email": NOA, "role": "student", "institution_id": place})
    page.goto(site.url + "/admin/users")
    page.click("[data-tab=disabled]")
    expect(page.locator(".message strong")).to_have_text("No disabled users")
    page.get_by_role("searchbox").fill("zzz")
    expect(page.locator(".message strong")).to_have_text("No user matches")
    page.locator(".message").get_by_role("button", name="Clear filters").click()
    expect(page.locator(".message strong")).to_have_text("No disabled users")
    expect(row(page, NOA)).to_have_count(0)
    page.set_viewport_size(PHONE)
    page.click("[data-tab=unassigned]")
    page.wait_for_timeout(100)
    row_box, box = (page.locator(name).bounding_box() for name in (".tabs", "[data-tab=unassigned]"))
    assert box["x"] >= row_box["x"] - 1 and box["x"] + box["width"] <= row_box["x"] + row_box["width"] + 1  # the open tab is not cut


def test_a_refusal_is_seen_also_after_its_window_was_closed(site, visit):
    page = visit()
    enter(site, page, ADMIN)
    page.wait_for_url("**/admin")
    page.request.post(site.url + "/api/admin/institutions", data={"name": "Ariel University"})
    page.goto(site.url + "/admin/institutions/1")
    waiting = []
    page.route("**/deactivate", waiting.append)
    page.locator("#page").get_by_role("button", name="Disable institution").click()
    page.locator("dialog").get_by_role("button", name="Disable institution").click()
    page.wait_for_function("document.querySelector('dialog .danger').disabled")
    page.keyboard.press("Escape")
    expect(page.locator("dialog")).to_have_count(0)
    waiting[0].abort()
    expect(page.locator("#toast.error")).to_contain_text("Unable to reach SmartClass")
    # A file that misses its box does not open instead of the page.
    assert page.evaluate("""() => { const data = new DataTransfer(); data.items.add(new File(['x'], 'people.csv'));
        const event = new DragEvent('drop', {bubbles: true, cancelable: true, dataTransfer: data});
        document.querySelector('h1').dispatchEvent(event); return event.defaultPrevented; }""")


def test_a_window_on_a_very_low_screen_leaves_room_for_its_fields(site, visit):
    """A page that is zoomed to 400% is 320 by 256. The buttons of the window used to cover all but a line of the form."""
    page = visit()
    enter(site, page, ADMIN)
    page.wait_for_url("**/admin")
    page.set_viewport_size({"width": 320, "height": 256})
    press(page.locator(".page-actions"), "Add institution")
    page.fill("#field-name", "Ariel University")
    press(page, "Save")
    page.get_by_role("link", name="Ariel University").click()
    press(page.locator(".page-actions"), "Add user")
    page.focus("#field-email")
    seen = page.evaluate("""() => { const box = document.querySelector('.window-body').getBoundingClientRect(), all = document.querySelector('dialog').getBoundingClientRect();
      return Math.min(box.bottom, all.bottom) - Math.max(box.top, all.top); }""")
    assert seen > 180, seen  # a field with its name, and the one before it
    page.get_by_role("button", name="Save", exact=True).scroll_into_view_if_needed()
    assert sideways(page) <= 0


def test_the_keyboard_never_lands_on_something_hidden_on_a_phone(site, visit):
    """The heads of the table are not shown as cards. Their buttons used to take the focus one after the other."""
    page = visit(PHONE)
    enter(site, page, ADMIN)
    page.wait_for_url("**/admin")
    press(page.locator(".page-actions"), "Add institution")
    page.fill("#field-name", "Ariel University")
    press(page, "Save")
    expect(row(page, "Ariel University")).to_be_visible()
    page.evaluate("document.activeElement.blur()")
    seen = []
    while len(seen) < 40:
        page.keyboard.press("Tab")
        place = page.evaluate("() => { const e = document.activeElement, r = e.getBoundingClientRect(); return e === document.body ? null : [e.textContent.trim() || e.ariaLabel || e.id, r.width > 2 && r.height > 2 && !e.closest('thead')]; }")
        if place is None or place in seen:
            break
        seen.append(place)
    assert len(seen) > 4 and [name for name, shown in seen if not shown] == []
