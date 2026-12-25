"""The page of the quick tour is the app itself, and it may not reach the server."""


def test_the_tour_page_is_closed_to_the_outside(app):
    answer = app.get("/tour")
    rules = answer.headers["content-security-policy"]
    assert answer.status_code == 200 and "connect-src 'none'" in rules and "frame-ancestors 'self'" in rules
    assert "camera=()" in answer.headers["permissions-policy"] and answer.headers["x-frame-options"] == "SAMEORIGIN"
    text = answer.text
    assert text.index("tour/sample.js") < text.index("js/dom.js") < text.index("tour/stops.js") < text.index("tour/guide.js")


def test_the_other_pages_stay_out_of_frames_and_without_the_sample(app):
    answer = app.get("/")
    assert answer.headers["x-frame-options"] == "DENY" and "frame-ancestors 'none'" in answer.headers["content-security-policy"]
    assert "tour/sample.js" not in answer.text and "tour/guide.js" not in answer.text
