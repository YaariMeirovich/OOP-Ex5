"""The class plan runs a whole lecture: written on the course page, started from one button, seen on every screen."""
import pytest

from tests.browser.conftest import COURSE, open_lecture, sideways


def add_part(page, kind, title, minutes, options=()):
    page.click("[data-key=add-part]")
    page.select_option("#part-kind", kind)
    if title:
        page.fill("#part-title", title)
    page.fill("#part-minutes", str(minutes))
    for index, text in enumerate(options):
        page.fill(f"[data-key=answer{index}]", text)
    if options:
        page.check(".rn-option:nth-of-type(1) input[type=radio]")
    page.click(".rn-form [type=submit]")
    page.wait_for_selector(".rn-form", state="detached")


@pytest.mark.parametrize("hebrew", [False, True])
def test_the_plan_runs_the_lecture_on_every_screen(people, api, classroom, hebrew):
    lecturer, phone = classroom.lecturer, people("student@example.com", phone=True, hebrew=hebrew)
    for part in api(lecturer, "GET", f"/api/courses/{COURSE}/next-class")["parts"]:
        api(lecturer, "DELETE", f"/api/parts/{part['id']}")
    lecturer.evaluate("id => openCourseView(id)", COURSE)
    lecturer.wait_for_selector("[data-key=add-part]")
    add_part(lecturer, "task", "Draw a queue <b>now</b>", 5)
    add_part(lecturer, "question", "What leaves a queue first?", 3, ("The oldest", "The newest"))
    add_part(lecturer, "break", "", 10)
    lecturer.click(".rn-plan li:nth-child(3) [data-key^='Move up']")
    lecturer.wait_for_function("document.querySelectorAll('.rn-plan li')[1].innerText.includes('10 minutes')")
    lecturer.click(".rn-plan li:nth-child(2) [data-key^='Move down']")
    lecturer.wait_for_function("document.querySelectorAll('.rn-plan li')[2].innerText.includes('10 minutes')")

    api(lecturer, "POST", f"/api/sessions/{classroom.id}/close", {})
    lecture = api(lecturer, "POST", "/api/sessions/start", {"course_id": COURSE})["session_id"]
    open_lecture(lecturer, lecture)
    open_lecture(phone, lecture)
    lecturer.wait_for_selector("[data-key=start]")
    with lecturer.context.expect_page() as popup:
        lecturer.click("#btn-project")
    projector = popup.value
    lecturer.click("[data-key=start]")
    phone.wait_for_selector(".rn-task")
    assert phone.inner_text(".rn-task strong") == "Draw a queue <b>now</b>", "the text is never read as HTML"
    projector.wait_for_selector("#pj-stage[data-main=task]")
    clocks = [page.inner_text(place) for page, place in ((phone, ".rn-clock"), (projector, ".pj-task-clock"), (lecturer, ".rn-clock"))]
    seconds = [int(clock.split(":")[0]) * 60 + int(clock.split(":")[1]) for clock in clocks]
    assert max(seconds) - min(seconds) <= 3 and 280 < max(seconds) <= 300
    phone.click("[data-key=stuck]")
    lecturer.wait_for_function("document.querySelector('.rn-totals').innerText.includes('Fewer than 3')")
    phone.reload()  # the clock and the answer are saved
    phone.wait_for_selector("[data-key=stuck][aria-pressed=true]")
    assert sideways(phone) == 0 and sideways(lecturer) == 0
    lecturer.click("[data-key=more]")
    phone.wait_for_function("Number(document.querySelector('.rn-clock').textContent.split(':')[0]) >= 6")

    lecturer.click("[data-key=start]")
    phone.wait_for_selector(".rn-task", state="detached")
    projector.wait_for_selector("#pj-stage[data-main=poll]")
    lecturer.click("#btn-end-lecture")
    phone.click("[data-key=outline]")  # one line on a phone, until it is wanted
    phone.wait_for_selector(".rn-list li:nth-child(3)")
    phone.wait_for_selector(".rn-moved")  # the break was not reached
    phone.click(".rn-list [data-key^=poll]")
    phone.wait_for_function("document.activeElement.innerText.includes('What leaves a queue first?')")
    parts = api(lecturer, "GET", f"/api/courses/{COURSE}/next-class")["parts"]
    assert [part["kind"] for part in parts].count("break") == 1 and parts[-1]["moved_from"]


def test_a_slow_list_never_offers_the_running_part_again(people, api, classroom):
    """The clock comes at once and the list of parts can come late: the next button must already start the next part."""
    lecturer = classroom.lecturer
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/close", {})
    for title in ("First part", "Second part", "Third part"):
        api(lecturer, "POST", f"/api/courses/{COURSE}/parts", {"kind": "talk", "title": title, "minutes": 5})
    lecture = api(lecturer, "POST", "/api/sessions/start", {"course_id": COURSE})["session_id"]
    open_lecture(lecturer, lecture)
    lecturer.wait_for_selector(".rn-next:has-text('First part')")
    held, holding = [], [True]
    lecturer.route(f"**/api/sessions/{lecture}/parts", lambda route: held.append(route) if holding else route.continue_())
    lecturer.click("[data-key=start]")
    lecturer.wait_for_selector(".rn-now:has-text('First part')")
    lecturer.wait_for_timeout(800)
    assert "Second part" in lecturer.inner_text(".rn-next")
    slow = held.pop()
    old = slow.fetch()  # read now, and it arrives after a newer one
    holding.clear()
    lecturer.click("[data-key=start]")
    lecturer.wait_for_selector(".rn-now:has-text('Second part')")
    lecturer.wait_for_selector(".rn-next:has-text('Third part')")
    slow.fulfill(response=old)
    lecturer.wait_for_timeout(500)
    assert "Second part" in lecturer.inner_text(".rn-now") and "Third part" in lecturer.inner_text(".rn-next")
