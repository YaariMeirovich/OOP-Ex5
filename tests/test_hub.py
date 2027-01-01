"""The room itself: merging, retrying, slow phones and thread safety. No server is needed."""
import asyncio
import json
import threading
import time

import pytest

from backend.core import hub


class Phone:
    def __init__(self, delay=0.0):
        self.delay, self.received, self.closed = delay, [], None

    async def send_text(self, text):
        await asyncio.sleep(self.delay)
        self.received.append(json.loads(text))

    async def close(self, code):
        self.closed = code


def client(phone, email="a@example.com", role="student", login="login"):
    return hub.Client(phone, email, role, login)


def play(scenario):
    async def run():
        hub.start()
        try:
            await scenario()
        finally:
            await hub.stop()
    asyncio.run(run())


@pytest.fixture(autouse=True)
def counter(monkeypatch):
    """A lecture whose state is one number."""
    state = {"value": 0, "built": 0}

    def snapshot(_session_id):
        state["built"] += 1
        return {role: {"value": state["value"]} for role in ("lecturer", "student", "projector")}
    monkeypatch.setattr(hub, "snapshot", snapshot)
    monkeypatch.setattr(hub, "MERGE_SECONDS", 0.02)
    return state


def test_burst_is_merged_and_the_last_value_arrives(counter):
    phones = [Phone() for _ in range(20)]

    async def scenario():
        for phone in phones:
            hub.join(1, client(phone))
        for value in range(1, 101):
            counter["value"] = value
            hub.publish(1)
            await asyncio.sleep(0.001)
        await asyncio.sleep(0.3)
    play(scenario)
    assert all(phone.received[-1]["value"] == 100 for phone in phones)
    assert counter["built"] < 60


def test_publish_works_from_a_worker_thread(counter):
    phone = Phone()

    async def scenario():
        hub.join(1, client(phone))
        await asyncio.sleep(0.1)
        counter["value"] = 5
        await asyncio.to_thread(hub.publish, 1)
        hub.publish(999)  # nobody is in that lecture
        await asyncio.sleep(0.2)
    play(scenario)
    assert phone.received[-1]["value"] == 5


def test_slow_phone_does_not_delay_the_class(counter, monkeypatch):
    monkeypatch.setattr(hub, "SEND_TIMEOUT", 0.6)
    slow, stalled, fast = Phone(0.25), Phone(60), Phone()

    async def scenario():
        for phone in (slow, stalled, fast):
            hub.join(1, client(phone))
        await asyncio.sleep(0.05)
        for value in range(1, 6):
            counter["value"] = value
            hub.publish(1)
            await asyncio.sleep(0.04)
        assert fast.received[-1]["value"] == 5  # well before the stalled phone times out
        await asyncio.sleep(0.9)
        assert len(hub._rooms[1].clients) == 2
    play(scenario)
    assert slow.received[-1]["value"] == 5 and len(slow.received) < len(fast.received)
    assert stalled.closed == 1011 and not stalled.received


def test_failed_snapshot_is_retried(monkeypatch):
    monkeypatch.setattr(hub, "RETRY_SECONDS", 0.02, raising=False)
    phone, answers = Phone(), iter([RuntimeError("database is locked")])

    def snapshot(_session_id):
        for error in answers:
            raise error
        return {"student": {"value": 1}}
    monkeypatch.setattr(hub, "snapshot", snapshot)

    async def scenario():
        hub.join(1, client(phone))
        await asyncio.sleep(0.3)
    play(scenario)
    assert phone.received == [{"type": "state", "value": 1}]


def test_online_is_safe_while_students_join_and_leave():
    async def scenario():
        for number in range(100):
            hub.join(1, client(Phone(), f"{number}@example.com"))
        hub.join(1, client(Phone(), "0@example.com"))  # second tab of the same student
        hub.join(1, client(Phone(), "t@example.com", "projector"))
        assert hub.online(1) == 100 and hub.online(2) == 0
        clients, stop, errors = hub._rooms[1].clients, time.time() + 1, []

        def churn():
            while time.time() < stop:
                extra = client(Phone(), "x@example.com")
                clients.add(extra)
                clients.discard(extra)

        def read():
            while time.time() < stop:
                try:
                    hub.online(1)
                except RuntimeError as error:
                    errors.append(error)
        threads = [threading.Thread(target=churn), threading.Thread(target=read)]
        for thread in threads:
            thread.start()
        await asyncio.to_thread(lambda: [thread.join() for thread in threads])
        assert not errors
    play(scenario)


def test_kick_and_empty_rooms():
    phones = {name: Phone() for name in ("login1", "login1-projector", "login2", "other")}

    async def scenario():
        clients = {name: client(phone, "b@example.com" if name == "other" else "a@example.com",
                                login=name.split("-")[0]) for name, phone in phones.items()}
        for item in clients.values():
            hub.join(1, item)
        hub.kick("a@example.com", login_id="login1")
        await asyncio.sleep(0.05)
        assert [phone.closed for phone in phones.values()] == [4401, 4401, None, None]
        hub.kick("a@example.com", session_ids=[2])
        hub.kick("a@example.com", session_ids=[1])
        await asyncio.sleep(0.05)
        assert phones["login2"].closed == 4403 and phones["other"].closed is None
        for item in clients.values():
            hub.leave(1, item)
        assert not hub._rooms
    play(scenario)


def test_what_one_person_did_reaches_only_the_screens_of_that_person():
    phones = {name: Phone() for name in ("phone", "laptop", "somebody", "next-lecture")}

    async def scenario():
        for name, phone in phones.items():
            hub.join(2 if name == "next-lecture" else 1, client(phone, "b@example.com" if name == "somebody" else "a@example.com"))
        await asyncio.sleep(0.05)  # everybody got the first state
        for phone in phones.values():
            phone.received.clear()
        hub.tell(1, "a@example.com", {"lost": True})
        await asyncio.sleep(0.05)
        assert {name: phone.received for name, phone in phones.items()} == {
            "phone": [{"lost": True}], "laptop": [{"lost": True}], "somebody": [], "next-lecture": []}
    play(scenario)
