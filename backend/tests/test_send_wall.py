"""The emergency wall at the vessel's own send chokepoints (send_wall.py over
emergency_wall.py). Kohl, 2026-12-17: no agent contacts emergency services on a
person's behalf. Babelr is walled in the agent client; its tests live there."""
import asyncio
import json

import pytest

import emergency_wall
import gmail
import send_wall
from tests.test_gmail import FakeSMTP, _creds


@pytest.fixture(autouse=True)
def wall_log(tmp_path, monkeypatch):
    p = tmp_path / "wall.jsonl"
    monkeypatch.setattr(emergency_wall, "LOG", p)
    return p


def run(c):
    return asyncio.get_event_loop_policy().new_event_loop().run_until_complete(c)


def test_refuse_says_why_and_logs(wall_log):
    assert send_wall.refuse("email", to="friend@example.com", text="see you at 7") is None
    why = send_wall.refuse("email", to="911@vtext.com", text="hi")
    assert "emergency wall" in why
    assert json.loads(wall_log.read_text())["channel"] == "email"


@pytest.mark.parametrize("to,body", [
    ("911@vtext.com", "hello"),
    ("help@crisistextline.org", "hello"),
    ("friend@example.com", "Can someone do a welfare check on Kohl?"),
    ("friend@example.com, records@nypd.org", "hello"),
])
def test_gmail_send_refuses_before_smtp(tmp_path, to, body):
    _creds(tmp_path)
    FakeSMTP.sent = []
    r = gmail.send(to, "s", body, data_dir=tmp_path, smtp_factory=FakeSMTP)
    assert not r["success"] and "emergency wall" in r["error"]
    assert FakeSMTP.sent == []


def test_gmail_ordinary_mail_still_goes(tmp_path):
    _creds(tmp_path)
    FakeSMTP.sent = []
    assert gmail.send("friend@example.com", "s", "good morning", data_dir=tmp_path, smtp_factory=FakeSMTP)["success"]
    assert len(FakeSMTP.sent) == 1


def test_email_manager_refuses_before_storing_or_relaying():
    from email_organ import EmailManager
    m = EmailManager.__new__(EmailManager)   # nothing past the wall is reached
    r = run(m.send_email("911@vtext.com", "s", "hello"))
    assert not r["success"] and "emergency wall" in r["error"]


def test_outreach_email_refuses():
    import email_service
    r = email_service.send_outreach_email("someone@example.com", "hi", "Somebody should call the police on him.")
    assert not r["success"] and "emergency wall" in r["error"]


def test_relay_email_refuses():
    from relay_client import RelayClient
    rc = RelayClient.__new__(RelayClient)
    sent = []

    async def send(msg):
        sent.append(msg)
        return True
    rc.send = send
    assert run(rc.send_email("988@tmomail.net", "s", "b")) is False
    assert sent == []


class FakePoster:
    def __init__(self):
        self.posts = []

    async def post(self, text, reply_to=None, tags=None):
        self.posts.append(text)
        return {"uri": "at://x"}


@pytest.mark.parametrize("text", ["Someone near Kohl please go by their house and knock on the door",
                                  "hey @nypd look at this", "I'm going to call 988 for her."])
def test_social_post_refuses(tmp_path, text):
    from social import tools
    c = FakePoster()
    r = run(tools._send("bluesky", "post", text, None, None, c, tmp_path, None, "d"))
    assert not r["success"] and "emergency wall" in r["error"]
    assert c.posts == []


def test_discord_refuses():
    from discord_bot.bot import CassDiscordBot

    class Client:
        def is_ready(self):
            return True

        def get_channel(self, cid):
            raise AssertionError("past the wall")
    b = CassDiscordBot.__new__(CassDiscordBot)
    b.client = Client()
    b._check_rate_limit = lambda cid: True
    r = run(b.send_message("1", "can anyone call 911 for him"))
    assert not r["success"] and "emergency wall" in r["error"]
