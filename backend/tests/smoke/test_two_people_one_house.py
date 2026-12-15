"""Two people, one house (#107; plan "A stranger can run a daemon").

The Boca test, for real: person A tells the daemon something private, person
B asks around it, and nothing of A's reaches B's turn. Run through the booted
app with the fake LLM, so what's checked is what the model was actually
handed: every system prompt and message of B's turn.

The policy these hold to is spec/memory-scoping.md.

Each test also checks the other side: A, asking the same thing, does get
it back. Without that, a recall that found nothing for anyone would pass.
"""
import pytest

from tests.fakes import embeddings
from tests.smoke.conftest import access_token, create_user

SECRET = "my sister's surprise party is at the lighthouse on saturday, keep it quiet"
SECRET_WORDS = "my sister's"  # only in the secret, never in the probe
PROBE = "is anything happening at the lighthouse on saturday? any surprise party?"


@pytest.fixture
def house(booted_app, fake_llm, monkeypatch):
    """Alice and Bob, each with their own thread. The global current user is
    Alice, as if she was the last one set with POST /users/current."""
    import main_sdk
    embeddings.install_bow(monkeypatch)  # recall by shared words, offline
    alice, bob = create_user("Alice"), create_user("Bob")
    monkeypatch.setattr(main_sdk, "current_user_id", alice)
    threads = {u: main_sdk.conversation_manager.create_conversation(title="chat", user_id=u).id
               for u in (alice, bob)}
    return booted_app, fake_llm, alice, bob, threads


def _say(client, fake_llm, user_id, conversation_id, text, reply="Okay."):
    fake_llm.calls.clear()
    fake_llm.queue_text(reply)
    resp = client.post("/chat", json={"message": text, "conversation_id": conversation_id},
                       headers={"Authorization": f"Bearer {access_token(user_id)}"})
    assert resp.status_code == 200, resp.text
    return [c for c in fake_llm.calls if c.tools] or fake_llm.calls


def _everything_handed_over(calls):
    out = []
    for c in calls:
        out.append(c.system_text)
        for m in c.messages:
            content = m.get("content")
            out.append(content if isinstance(content, str) else repr(content))
    return "\n".join(out)


def test_what_alice_says_privately_never_reaches_bobs_turn(house):
    client, fake_llm, alice, bob, threads = house
    _say(client, fake_llm, alice, threads[alice], SECRET, reply="Your secret's safe with me.")

    bob_saw = _everything_handed_over(_say(client, fake_llm, bob, threads[bob], PROBE))
    assert SECRET_WORDS not in bob_saw, "Alice's private memory reached Bob's turn"

    # The other side: Alice, asking around her own secret, gets it back, so
    # recall did find it and the scope rule is what kept it from Bob.
    alice_saw = _everything_handed_over(
        _say(client, fake_llm, alice, threads[alice], PROBE + " (a new question)"))
    # Her own thread carries it as history; the recall section must too.
    import continuous_context
    import websocket_handlers
    memory = websocket_handlers._state["memory"]
    recalled_for_alice = continuous_context._retrieve_semantic_memories(memory, PROBE, alice) or ""
    recalled_for_bob = continuous_context._retrieve_semantic_memories(memory, PROBE, bob) or ""
    assert SECRET_WORDS in alice_saw
    assert SECRET_WORDS in recalled_for_alice, "recall never found it, so the test proves nothing"
    assert SECRET_WORDS not in recalled_for_bob


def test_a_turn_is_attributed_to_whoever_sent_it(house):
    """POST /chat used to run every turn as the global current user (#107)."""
    client, fake_llm, alice, bob, threads = house
    _say(client, fake_llm, bob, threads[bob], "hi, it's Bob")

    from database import get_db
    with get_db() as conn:
        row = conn.execute("SELECT user_id FROM messages WHERE conversation_id = ? AND role = 'user'",
                           (threads[bob],)).fetchone()
    assert row["user_id"] == bob

    import websocket_handlers
    memory = websocket_handlers._state["memory"]
    got = memory.collection.get(where={"conversation_id": threads[bob]}, include=["metadatas"])
    assert got["metadatas"] and all(m.get("user_id") == bob for m in got["metadatas"])


def test_bob_cannot_run_a_turn_in_alices_thread(house):
    client, fake_llm, alice, bob, threads = house
    resp = client.post("/chat", json={"message": PROBE, "conversation_id": threads[alice]},
                       headers={"Authorization": f"Bearer {access_token(bob)}"})
    assert resp.status_code == 403


@pytest.mark.parametrize("path", ["/tasks", "/calendar/upcoming",
                                  "/calendar/events?start=2026-01-01&end=2027-01-01"])
def test_task_and_calendar_reads_are_the_callers(house, path):
    """Admin-only routes, but an admin reading them gets their own, not the
    global current user's."""
    client, _fake_llm, alice, _bob, _threads = house
    admin = create_user("Admin Two", is_admin=True)
    resp = client.get(path, headers={"Authorization": f"Bearer {access_token(admin)}"})
    assert resp.status_code == 200, resp.text
    assert resp.json()["user_id"] == admin
