"""Problems that simulated students, lecturers and a QA reviewer found by using the finished pages."""
from tests.browser.conftest import COURSE, open_lecture, sideways


def test_back_and_reload_stay_inside_the_app(people, classroom):
    phone = people("student@example.com", phone=True)
    phone.evaluate("id => openCourseView(id)", COURSE)
    phone.wait_for_selector("#course-view-section:not(.hidden)")
    open_lecture(phone, classroom.id)
    phone.go_back()
    phone.wait_for_selector("#course-view-section:not(.hidden)")
    phone.reload()
    phone.wait_for_selector("#course-view-section:not(.hidden)")
    phone.go_back()
    phone.wait_for_selector("#dashboard-section:not(.hidden)")
    phone.go_forward()
    phone.wait_for_selector("#course-view-section:not(.hidden)")


def test_a_break_after_a_vote_reaches_the_projector(api, classroom):
    lecturer = classroom.lecturer
    classroom.slides()
    open_lecture(lecturer, classroom.id)
    with lecturer.context.expect_page() as popup:
        lecturer.click("#btn-project")
    projector = popup.value

    def part(**json):
        api(lecturer, "POST", f"/api/courses/{COURSE}/parts", {"minutes": 5, "session_id": classroom.id, "start": True, **json})
    part(kind="question", title="Which one?", options=["This", "That"])
    projector.wait_for_selector("#pj-stage[data-main=poll]")
    part(kind="break", title="Break")
    projector.wait_for_selector("#pj-stage[data-main=task]")
    projector.click("#pj-switch")
    projector.wait_for_selector("#pj-stage[data-main=slide]")
    projector.click("#pj-switch")
    projector.wait_for_selector("#pj-stage[data-main=task]")


def test_a_double_click_on_start_does_not_end_the_part(api, classroom):
    lecturer = classroom.lecturer
    api(lecturer, "POST", f"/api/courses/{COURSE}/parts", {"kind": "talk", "title": "Loops", "minutes": 5, "session_id": classroom.id})
    open_lecture(lecturer, classroom.id)
    lecturer.dblclick("[data-key=start]")
    lecturer.wait_for_selector("[data-key=end]")
    lecturer.wait_for_timeout(600)
    assert lecturer.locator("[data-key=end]").count() == 1
    assert lecturer.evaluate("document.activeElement !== document.body"), "the keyboard keeps its place"


def test_the_next_class_comes_back_after_a_half_written_answer(api, classroom):
    lecturer = classroom.lecturer
    api(lecturer, "POST", f"/api/courses/{COURSE}/promises", {"text": "Send the proof"})
    lecturer.evaluate("id => openCourseView(id)", COURSE)
    lecturer.click(".po-list .btn")
    lecturer.fill("#promise-answer", "Half an")
    open_lecture(lecturer, classroom.id)
    lecturer.evaluate("id => openCourseView(id)", COURSE)
    lecturer.wait_for_selector("#course-next [data-key=add-part]")


def test_a_long_course_name_fits_a_phone(people, api, classroom):
    api(classroom.lecturer, "PATCH", f"/api/courses/{COURSE}", {"title": "Introduction to the theory and practice of very long course names in higher education"})
    phone = people("student@example.com", phone=True)
    open_lecture(phone, classroom.id)
    phone.wait_for_timeout(400)
    assert sideways(phone) == 0
