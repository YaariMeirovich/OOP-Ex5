"""Gemini client: retries, fallback model and readable errors. Google is replaced at the HTTP layer."""
import io
import json

import httpx
import pytest

from backend.classroom import count, unclear
from backend.homework import review
from backend.learning import practice_ai
from backend.services import ai


def answer(text):
    return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": text}]}}]})


def failure(status, message="broken"):
    return httpx.Response(status, json={"error": {"message": message}})


@pytest.fixture
def google(monkeypatch):
    """Set google.replies; every request is recorded in google.calls."""
    class Google:
        replies, calls, sleeps = [], [], []
    Google.replies, Google.calls, Google.sleeps = [], [], []

    def handle(self, request):
        request.read()
        Google.calls.append(request)
        reply = Google.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", handle)
    monkeypatch.setattr(ai.time, "sleep", Google.sleeps.append)
    return Google


def models_called(google):
    return [call.url.path.split("/")[-1].split(":")[0] for call in google.calls]


def test_no_key_never_calls_google():
    assert ai.ready() is False
    with pytest.raises(ai.GeminiError, match="not configured"):
        ai.generate([{"text": "hi"}])


def test_success_sends_key_in_header_and_json_mode(google):
    google.replies = [answer("hello")]
    assert ai.generate([{"text": "hi"}], json_mode=True) == "hello"
    call = google.calls[0]
    assert call.headers["x-goog-api-key"] == "test-key" and "test-key" not in str(call.url)
    assert json.loads(call.content)["generationConfig"] == {"responseMimeType": "application/json"}


def test_thinking_parts_are_not_part_of_the_answer(google):
    google.replies = [httpx.Response(200, json={"candidates": [{"content": {"parts": [
        {"text": "secret plan", "thought": True}, {"text": "result"}]}}]})]
    assert ai.generate([]) == "result"


def test_busy_model_is_retried(google):
    google.replies = [failure(503), answer("ok")]
    assert ai.generate([]) == "ok"
    assert models_called(google) == [ai.DEFAULT_MODEL] * 2 and google.sleeps == [2]


def test_fallback_model_after_two_busy_answers(google):
    google.replies = [failure(429), httpx.ReadTimeout("slow"), answer("ok")]
    assert ai.generate([]) == "ok"
    assert models_called(google) == [ai.DEFAULT_MODEL, ai.DEFAULT_MODEL, ai.DEFAULT_FALLBACK_MODEL]


def test_unknown_model_goes_straight_to_fallback(google):
    google.replies = [failure(404), answer("ok")]
    assert ai.generate([]) == "ok"
    assert models_called(google) == [ai.DEFAULT_MODEL, ai.DEFAULT_FALLBACK_MODEL] and google.sleeps == []


def test_gives_up_with_googles_message(google):
    google.replies = [failure(503, "high demand") for _ in range(4)]
    with pytest.raises(ai.GeminiError, match="high demand") as error:
        ai.generate([])
    assert error.value.status == 503 and len(google.calls) == 4


def test_bad_key_is_not_retried(google):
    google.replies = [failure(403, "bad key")]
    with pytest.raises(ai.GeminiError) as error:
        ai.generate([])
    assert error.value.status == 403 and len(google.calls) == 1


def test_model_without_media_resolution(google):
    google.replies = [failure(400, "Media resolution is not supported"), answer("ok")]
    assert ai.generate([], config={"mediaResolution": "LOW"}) == "ok"
    assert "generationConfig" not in json.loads(google.calls[1].content) or \
        json.loads(google.calls[1].content)["generationConfig"] == {}


@pytest.mark.parametrize("reply", [
    httpx.Response(200, json={"promptFeedback": {"blockReason": "SAFETY"}}),
    httpx.Response(200, json={"candidates": [{"content": {}}]}),
    httpx.Response(200, text="not json"),
    httpx.Response(200, json=["unexpected"])])
def test_blocked_or_odd_answers_are_errors(google, reply):
    google.replies = [reply]
    with pytest.raises(ai.GeminiError):
        ai.generate([])


def test_files_api_upload_and_wait(google):
    google.replies = [
        httpx.Response(200, headers={"x-goog-upload-url": "https://generativelanguage.googleapis.com/up"}),
        httpx.Response(200, json={"file": {"name": "files/1", "state": "PROCESSING"}}),
        httpx.Response(200, json={"name": "files/1", "state": "ACTIVE", "uri": "u"})]
    file = ai.upload_file(io.BytesIO(b"video"), 5, "video/mp4", "lecture-1")
    assert google.calls[1].content == b"video"
    assert ai.wait_until_active(file)["uri"] == "u"


def test_files_api_failure_states(google):
    google.replies = [failure(400, "no space")]
    with pytest.raises(ai.GeminiError, match="starting the upload"):
        ai.upload_file(io.BytesIO(b"v"), 1, "video/mp4", "x")
    with pytest.raises(ai.GeminiError, match="could not process"):
        ai.wait_until_active({"state": "FAILED"})


def test_a_chat_moves_to_the_backup_model_at_once(google):
    google.replies = [httpx.ReadTimeout("slow"), answer("ok")]
    past = [{"role": "user", "parts": [{"text": "hi"}]}, {"role": "model", "parts": [{"text": "hello"}]}]
    assert ai.generate([{"text": "why?"}], system="Be kind", history=past, tries=1) == "ok"
    assert models_called(google) == [ai.DEFAULT_MODEL, ai.DEFAULT_FALLBACK_MODEL] and google.sleeps == []
    sent = json.loads(google.calls[1].content)
    assert sent["contents"] == [*past, {"role": "user", "parts": [{"text": "why?"}]}]
    assert sent["systemInstruction"] == {"parts": [{"text": "Be kind"}]}


def test_a_refused_setting_is_dropped_and_not_counted_as_a_try(google):
    google.replies = [failure(400, "Thinking level is not supported for this model"), answer("ok")]
    assert ai.generate([], config={"thinkingConfig": {"thinkingLevel": "low"}}, tries=1) == "ok"
    assert models_called(google) == [ai.DEFAULT_MODEL] * 2
    assert [json.loads(call.content)["generationConfig"] for call in google.calls] == [{"thinkingConfig": {"thinkingLevel": "low"}}, {}]


def test_the_backup_model_may_take_longer(google):
    google.replies = [httpx.ReadTimeout("slow"), answer("ok")]
    ai.generate([], tries=1, timeout=15, backup_timeout=30)
    assert [call.extensions["timeout"]["read"] for call in google.calls] == [15, 30]


def test_an_answer_in_pieces_is_joined_as_it_is(google):
    google.replies = [httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "a sta"}, {"text": "ck"}]}}]})]
    assert ai.generate([]) == "a stack"


def test_a_quick_answer_comes_from_the_light_model_first(google):
    google.replies = [failure(503), answer("ok")]
    assert ai.generate([], tries=1, quick=True) == "ok"
    assert models_called(google) == [ai.DEFAULT_FALLBACK_MODEL, ai.DEFAULT_MODEL]


def test_an_answer_that_was_cut_says_so(google):
    def reply(reason):
        return httpx.Response(200, json={"candidates": [{"finishReason": reason, "content": {"parts": [{"text": "x"}]}}]})
    google.replies, finish = [reply("MAX_TOKENS"), reply("STOP")], {}
    ai.generate([], finish=finish)
    assert finish == {"cut": True, "model": ai.DEFAULT_MODEL}
    ai.generate([], finish=finish)
    assert finish == {"cut": False, "model": ai.DEFAULT_MODEL}


def test_a_model_that_is_used_up_for_today_is_not_asked_again(google):
    google.replies = [failure(429, "Generate content requests per day limit exceeded on Free Tier"), answer("ok")]
    assert ai.generate([]) == "ok" and models_called(google) == [ai.DEFAULT_MODEL, ai.DEFAULT_FALLBACK_MODEL]


def test_the_backup_model_says_why_it_answered(google):
    google.replies, finish = [failure(429), failure(429), answer("ok")], {}
    ai.generate([], finish=finish)
    assert finish["model"] == ai.DEFAULT_FALLBACK_MODEL and "429" in finish["instead"]
    google.replies = [answer("ok")]
    ai.generate([], finish=finish)
    assert finish["model"] == ai.DEFAULT_MODEL and "instead" not in finish


def test_a_lost_question_does_not_lose_the_upload(google):
    google.replies = [httpx.ConnectError("no network"), failure(503, "busy"), httpx.Response(200, json={"name": "files/1", "state": "ACTIVE", "uri": "u"})]
    assert ai.wait_until_active({"name": "files/1", "state": "PROCESSING"})["uri"] == "u"
    google.replies = [failure(403, "bad key")]
    with pytest.raises(ai.GeminiError, match="bad key"):
        ai.wait_until_active({"name": "files/1", "state": "PROCESSING"})


@pytest.mark.parametrize("clean", [review.clean_assessment, practice_ai.clean_verdict, count.read_heads, lambda reply: unclear.clean_report(reply, {1})])
@pytest.mark.parametrize("reply", ["[" * 200_000, '{"a":' * 100_000])
def test_an_answer_of_endless_brackets_is_refused_like_any_bad_answer(clean, reply):
    with pytest.raises(ValueError):
        clean(reply)


def test_half_an_emoji_does_not_stop_the_saving():
    _, feedback = practice_ai.clean_verdict(r'{"result": "right", "feedback": "Well done \ud83d"}')
    assert feedback == "Well done ?"
    assert practice_ai.clean_verdict(r'{"result": "right", "feedback": "\ud83d\ude00 כן"}')[1] == "😀 כן"


def test_a_score_of_endless_digits_is_not_a_score():
    with pytest.raises(ValueError, match="no valid score"):
        review.clean_assessment('{"review": "Good", "score": 1%s}' % ("0" * 400))


@pytest.mark.parametrize("odd", ["null", '"text"', "{}", '{"title": "No slides", "slides": null}'])
def test_one_odd_topic_does_not_lose_the_report(odd):
    report = unclear.clean_report('{"overview": "Stacks", "topics": [%s, {"title": "Push", "slides": [1, 9]}]}' % odd, {1})
    assert report["topics"][-1] == {"title": "Push", "slides": [1], "why": "", "idea": ""}
