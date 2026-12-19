"""Importers (importers.py, Plans 2163ab84). Made-up fixtures only: nobody's real export."""
import io
import json
import zipfile

import pytest

import companion_layers as cl
import importers as im


def blob(o):
    return json.dumps(o).encode()


CHATGPT = [{
    "id": "g1", "title": "Bakery nights", "create_time": 1735689600, "update_time": 1735689900,
    "current_node": "c2",
    "mapping": {
        "root": {"message": None, "parent": None},
        "s": {"parent": "root", "message": {"author": {"role": "system"}, "content": {"parts": ["sys"]}}},
        "u1": {"parent": "s", "message": {"author": {"role": "user"}, "create_time": 1735689600,
                                           "content": {"parts": ["Night shift at the bakery again."]}}},
        "c1": {"parent": "u1", "message": {"author": {"role": "assistant"}, "create_time": 1735689660,
                                            "content": {"parts": ["An abandoned draft reply."]}}},
        "c2": {"parent": "u1", "message": {"author": {"role": "assistant"}, "create_time": 1735689700,
                                            "content": {"parts": ["Bring tea for the night shift."]}}},
    },
}]

CLAUDE = [{"uuid": "k1", "name": "Lighthouse", "created_at": "2025-03-02T10:00:00Z",
           "chat_messages": [
               {"sender": "human", "text": "", "content": [{"type": "text", "text": "We saw the lighthouse."}],
                "created_at": "2025-03-02T10:00:00Z"},
               {"sender": "assistant", "text": "Spiral stairs?", "created_at": "2025-03-02T10:01:00Z"}]}]

CAI_HISTORIES = {"info": {"character": {"name": "Wren"}}, "histories": {"histories": [
    {"external_id": "h1", "msgs": [
        {"src": {"name": "Wren", "is_human": False}, "text": "Hello, traveller.", "created": "2024-05-01T08:00:00Z"},
        {"src": {"name": "Sam", "is_human": True}, "text": "Hi Wren.", "created": "2024-05-01T08:01:00Z"}]},
    {"external_id": "h2", "msgs": [
        {"src": {"name": "Wren", "is_human": False}, "text": "Back again?"}]}]}}

CAI_TURNS = {"chat_id": "t1", "turns": [
    {"author": {"name": "Sam", "is_human": True}, "create_time": "2024-06-01T09:01:00Z",
     "candidates": [{"candidate_id": "a", "raw_content": "Tell me a story."}]},
    {"author": {"name": "Wren"}, "create_time": "2024-06-01T09:02:00Z", "primary_candidate_id": "y",
     "candidates": [{"candidate_id": "x", "raw_content": "Swiped away."},
                    {"candidate_id": "y", "raw_content": "Once, a lighthouse keeper..."}]},
]}

REPLIKA = [
    {"content": {"type": "text", "text": "How was your day?"},
     "meta": {"nature": "Robot", "timestamp": "2023-02-01T20:00:00Z"}},
    {"content": {"type": "text", "text": "Long. The bus was late."},
     "meta": {"nature": "Customer", "timestamp": "2023-02-01T20:01:00Z"}},
]

REPLIKA_CSV = "Timestamp,From,Text\n2023-02-01 20:00,Mira,How was your day?\n2023-02-01 20:01,Customer,Long.\n"

CARD_V2 = {"spec": "chara_card_v2", "data": {
    "name": "Wren", "description": "A dry, curious lighthouse keeper.", "personality": "patient",
    "scenario": "", "first_mes": "Hello, traveller.", "alternate_greetings": ["Evening."]}}


def test_chatgpt_follows_the_branch_the_person_ended_on():
    p = im.parse(blob(CHATGPT), "conversations.json")
    assert p.source == "chatgpt"
    (c,) = p.conversations
    assert [(m.role, m.text) for m in c.messages] == [
        ("user", "Night shift at the bakery again."), ("assistant", "Bring tea for the night shift.")]
    assert c.created_at.startswith("2025-01-01")


def test_claude_reads_content_blocks_and_zip():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("export/conversations.json", json.dumps(CLAUDE))
    p = im.parse(buf.getvalue(), "export.zip")
    assert p.source == "claude"
    assert [m.role for m in p.conversations[0].messages] == ["user", "assistant"]
    assert p.conversations[0].messages[0].text == "We saw the lighthouse."


def test_characterai_histories_shape():
    p = im.parse(blob(CAI_HISTORIES), "wren.json")
    assert p.source == "characterai"
    assert len(p.conversations) == 2
    c = p.conversations[0]
    assert c.character == "Wren"
    assert [m.role for m in c.messages] == ["assistant", "user"]


def test_characterai_turns_keeps_the_primary_candidate():
    (c,) = im.parse(blob(CAI_TURNS), "chat.json").conversations
    assert [m.text for m in c.messages] == ["Tell me a story.", "Once, a lighthouse keeper..."]
    assert c.messages[0].role == "user"


def test_replika_json_and_csv():
    (c,) = im.parse(blob(REPLIKA), "replika.json").conversations
    assert [m.role for m in c.messages] == ["assistant", "user"]
    (c2,) = im.parse(REPLIKA_CSV.encode(), "chat.csv").conversations
    assert c2.character == "Mira"
    assert [m.role for m in c2.messages] == ["assistant", "user"]


def test_replika_csv_without_columns_says_what_it_needs():
    with pytest.raises(im.ImportFormatError, match="text column"):
        im.parse(b"a,b\n1,2\n", "x.csv")


def test_character_card_v2_and_v1():
    p = im.parse(blob(CARD_V2), "wren.json")
    assert p.persona.name == "Wren"
    heads = [h for h, _ in p.persona.sections]
    assert heads == ["Description", "Personality", "First message", "Alternate greeting 1"]
    v1 = {"name": "Wren", "description": "Keeper.", "personality": "dry", "first_mes": "Hi."}
    assert im.parse(blob(v1), "card.json").persona.source == "character-card"


def test_markdown_persona_splits_at_headings():
    md = "# Wren\n\nA keeper of lights.\n\n## Voice\nDry, short sentences.\n\n## Likes\nFog.\n"
    p = im.parse(md.encode(), "wren.md")
    assert p.persona.name == "Wren"
    assert ("Voice", "Dry, short sentences.") in p.persona.sections
    plain = im.parse(b"Just a paragraph about Wren.", "wren.txt").persona
    assert plain.sections == [("", "Just a paragraph about Wren.")]


def test_unknown_json_is_refused_not_emptied():
    with pytest.raises(im.ImportFormatError, match="not a format this reads"):
        im.parse(blob({"hello": "world"}), "x.json")


def test_summary_counts():
    s = im.summary(im.parse(blob(CAI_HISTORIES), "w.json"))
    assert (s["conversations"], s["messages"], s["from_person"], s["from_ai"]) == (2, 3, 1, 2)
    assert s["characters"] == ["Wren"]


def test_companion_raw_layer_reads_the_new_formats():
    pv = cl.preview_raw(blob(CAI_HISTORIES), "wren.json")
    assert pv["kind"] == "characterai-export"
    assert pv["passages"] == 3
    assert cl.preview_raw(REPLIKA_CSV.encode(), "chat.csv")["kind"] == "replika-export"
    assert cl.preview_raw(blob(CARD_V2), "card.json")["kind"] == "character-card"
    # what it read before is unchanged
    assert cl.preview_raw(blob(CLAUDE), "conversations.json")["kind"] == "claude-export"


# ── backfill ────────────────────────────────────────────────────────────────

@pytest.fixture
def wren_id():
    from database.daemon import get_or_create_daemon
    return get_or_create_daemon("wren-import-test", name="Wren")


def _rows(daemon_id):
    from database import get_db
    with get_db() as conn:
        convs = conn.execute("SELECT id, title FROM conversations WHERE daemon_id = ?", (daemon_id,)).fetchall()
        msgs = conn.execute("SELECT m.role, m.content, m.provider FROM messages m JOIN conversations c "
                            "ON c.id = m.conversation_id WHERE c.daemon_id = ?", (daemon_id,)).fetchall()
    return convs, msgs


def test_backfill_needs_the_yes(wren_id):
    convs = im.parse(blob(CLAUDE), "c.json").conversations
    with pytest.raises(PermissionError):
        im.backfill(wren_id, convs, reviewed=False)
    assert im.preview_backfill(wren_id, convs)["written"] is False
    assert _rows(wren_id) == ([], [])


def test_backfill_writes_and_undo_removes_exactly_that_import(wren_id):
    from database.daemon import get_or_create_daemon
    other = get_or_create_daemon("other-import-test", name="Other")
    a = im.backfill(wren_id, im.parse(blob(CAI_HISTORIES), "w.json").conversations,
                    reviewed=True, import_id="aaaaaaaa")
    im.backfill(wren_id, im.parse(blob(CLAUDE), "c.json").conversations, reviewed=True, import_id="bbbbbbbb")
    im.backfill(other, im.parse(blob(CLAUDE), "c.json").conversations, reviewed=True, import_id="cccccccc")
    assert (a["conversations"], a["messages"]) == (2, 3)
    convs, msgs = _rows(wren_id)
    assert len(convs) == 3 and len(msgs) == 5
    assert any("[imported from characterai (Wren)]" in c["title"] for c in convs)
    assert {m["provider"] for m in msgs} == {"import:characterai", "import:claude"}

    with pytest.raises(ValueError, match="already in"):
        im.backfill(wren_id, im.parse(blob(CLAUDE), "c.json").conversations, reviewed=True, import_id="aaaaaaaa")

    undone = im.undo_backfill(wren_id, "aaaaaaaa")
    assert (undone["conversations_removed"], undone["messages_removed"]) == (2, 3)
    convs, msgs = _rows(wren_id)
    assert len(convs) == 1 and len(msgs) == 2
    assert len(_rows(other)[0]) == 1  # another daemon's import is untouched
    assert im.undo_backfill(other, "bbbbbbbb")["conversations_removed"] == 0  # not its import


def test_backfill_refuses_an_unknown_daemon():
    with pytest.raises(ValueError, match="no daemon"):
        im.backfill("nope", im.parse(blob(CLAUDE), "c.json").conversations, reviewed=True)


def test_exchanges_pair_and_join():
    c = im.Conversation("x", "t", "test", [
        im.Message("assistant", "Hello."), im.Message("user", "Hi."), im.Message("user", "You there?"),
        im.Message("assistant", "Yes."), im.Message("system", "ignored")])
    assert im.exchanges(c) == [("", "Hello.", None), ("Hi.\nYou there?", "Yes.", None)]
    c.messages.append(im.Message("user", "Bye."))
    assert im.exchanges(c)[-1] == ("Bye.", "", None)


def test_backfill_memory_and_undo(tmp_path):
    from memory import CassMemory
    mem = CassMemory(str(tmp_path / "chroma"), daemon_label="wren-import-test")
    convs = im.parse(blob(CAI_HISTORIES), "w.json").conversations
    with pytest.raises(PermissionError):
        im.backfill_memory(mem, convs, reviewed=False, import_id="dddddddd")
    before = mem.count()
    r = im.backfill_memory(mem, convs, reviewed=True, import_id="dddddddd", ai_name="Wren")
    assert r["exchanges"] == 3  # "Hello, traveller."; "Hi Wren." (no reply, still kept); "Back again?"
    got = mem.collection.get(where={"import_id": "dddddddd"})
    assert "Wren: Hello, traveller." in got["documents"]
    assert "User: Hi Wren." in got["documents"]
    assert all(m["source"] == "import" for m in got["metadatas"])
    with pytest.raises(ValueError, match="already in"):
        im.backfill_memory(mem, convs, reviewed=True, import_id="dddddddd")
    assert im.undo_backfill_memory(mem, "dddddddd")["exchanges_removed"] == 3
    assert mem.count() == before
