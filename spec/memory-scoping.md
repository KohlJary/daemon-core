# Memory scoping: who sees what

Status: in force. Issue #107, plan "A stranger can run a daemon", phase "Two
people, one house". The rule itself lives in `backend/memory/scope.py`; this
page says what it covers and where each piece is enforced.

A daemon in a house with more than one person keeps three kinds of memory:

| Kind | What it is | Who it comes up with |
|---|---|---|
| **A person's** | Conversations with them and summaries of those conversations; observations, profile notes and per-user journals about them; threads, open questions and things-to-raise filed under them | That person only |
| **The house's** | Conversations kept for a house place (a channel registered as `house` in `places.py`); conversations with house agents (PeopleDex entities of type `daemon`) | Anyone in the house, and the daemon on its own |
| **The daemon's own** | Journals, reflections, self-model, dreams, notes, anything not tagged with a person | Anywhere, in private and house context |

A memory belongs to the person its conversation is with: its `user_id`, or the
`user_id` of its conversation (summary chunks carry only `conversation_id`).
A conversation with nobody known (an unlinked channel or DM) is recalled by
nobody in private context. Public context (Discord channels, public posts)
recalls none of it.

## Who a turn is with

Every chat entry point runs the turn as the person who sent it:

| Entry point | Whose turn |
|---|---|
| WebSocket | The connection's token (or the localhost bypass user) |
| POST /chat | The authenticated caller (`caller_user_id`, `main_sdk.py`). Before #107 it was the global current user, so a second person's turn ran with the first person's memories |
| Relay, Home Assistant | The caller |
| Discord, Babelr | The linked user for that account, or nobody |

The global `current_user_id` (set with the deprecated `POST /users/current`)
is a fallback only for routes that authenticate nobody. A conversation can only
be continued by its owner (403 otherwise).

## Where it's enforced

The prompt (`continuous_context.py`):

- **Semantic memories**: `_scoped_recall` applies `recallable_with` to every
  candidate. Episodes need an owner who is the person present or a house agent.
  Other memories pass unless they're tagged with someone else.
- **Recent timeline, main-thread summary, working summary**: built from the
  present person's own conversations.
- **Relational context, things to raise**: looked up by the present person's
  user id.
- **Threads, open questions**: that person's, plus shared ones (`user_id IS NULL`).
- **Self-context**: the gap since this person last spoke. The daemon's lately-with
  partner section is only built when nobody is present (its own sessions).
- **House scope** (a DM with a housemate daemon): no person's conversations,
  observations, threads, questions or things to raise.

## The recall tool: memory, not a leak

`recall` and `recall_open` (`memory/recall.py`) let the daemon search its own
memory on purpose. They can return a memory from a conversation with someone
other than the person present, marked "from your conversation with someone
else: yours to be aware of, not to quote or attribute". In public turns
they leave out house places.

That's intended. Kohl, 2026-12-14: "that's just how memory works. i don't
suddenly forget what peter said to me when i'm talking to paul." What the
scope rule keeps out is pooling: nothing of one person's is put into another
person's turn unasked. What the daemon remembers and chooses to look up is
its own, and so is the judgment about what to say. The note on each result
is there to support that judgment.

## Tests

- `tests/test_memory_scope.py`, `tests/test_places.py`: the rule.
- `tests/smoke/test_two_people_one_house.py`: two synthetic users on the
  booted app with the fake LLM. A tells it something private. B asks around it
  and nothing of A's is in anything B's turn hands the model. A asks the same
  and gets it back, which shows recall found it. Turns are stored under
  whoever sent them, and task and calendar reads are the caller's.
