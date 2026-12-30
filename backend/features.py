"""
Feature levers: the one place every subsystem's on/off switch lives.

Why this exists: Cass starts a lot of things on her own (schedulers, spells,
loops, integrations). To test her, or to run her quietly, you need to switch
those off without editing code. Every lever here is checked once, at the point
where its subsystem STARTS (not deep inside it).

A fresh install starts nothing on its own: with no CASS_PROFILE the profile is
"fresh". A daemon that has lived with the levers' defaults (Cass, Eris) sets
CASS_PROFILE=full and keeps them. Plan "A stranger can run a daemon", phase 2.

How a lever's value is decided (first match wins):
  1. an in-process override (tests: features.override(...) / `levers` fixture)
  2. CASS_FEATURE_<NAME>=1/0          (e.g. CASS_FEATURE_THYMOS=0)
  3. CASS_PROFILE=fresh|full|quiet|test (see PROFILES below; unset means fresh)
  4. the legacy env var, if the lever has one (e.g. AUTONOMOUS_SCHEDULING_ENABLED)
  5. the lever's default

Profiles:
  fresh  - the default when CASS_PROFILE is unset, empty or unknown. Everything
           that starts on its own, spends LLM tokens unasked, talks to an outside
           service, or uses local hardware (mic, camera, speech) is off; prompt
           sections keep their defaults. Turn each piece on by name with
           CASS_FEATURE_<NAME>=1.
  full   - every lever at its own default: how Cass has run.
  test   - every lever off. Core chat (websocket, memory, SQLite) has no lever
           and always runs.
  quiet  - levers tagged "llm" (autonomous LLM spend) or "integration"
           (talks to an outside service) are off; the rest keep their value.

Rule: new subsystem = new lever here + a smoke test (see tests/README.md).
"""
from __future__ import annotations

import logging
import os
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Dict, Iterator, List, Optional, Tuple

logger = logging.getLogger(__name__)

ENV_PREFIX = "CASS_FEATURE_"
PROFILE_ENV = "CASS_PROFILE"

# Tags used by profiles.
LLM = "llm"                  # spends LLM tokens without a user asking
INTEGRATION = "integration"  # talks to an outside service/network
BACKGROUND = "background"    # runs on its own (loop, timer, event)
LOCAL = "local"              # local hardware/models (audio, camera)
PROMPT = "prompt"            # what reaches her prompt or her self-model; profiles leave these alone


@dataclass(frozen=True)
class Lever:
    name: str
    description: str
    default: bool = True
    tags: frozenset = field(default_factory=frozenset)
    # Legacy env vars that already gated this subsystem. Read with their
    # historical rule: on only when the value is "true" (case-insensitive).
    aliases: Tuple[str, ...] = ()
    # Where the lever is checked, for humans reading the table.
    where: str = ""

    @property
    def env_var(self) -> str:
        return ENV_PREFIX + self.name.upper()


def _lever(name, description, *tags, default=True, aliases=(), where=""):
    return Lever(name, description, default, frozenset(tags), tuple(aliases), where)


LEVERS: Dict[str, Lever] = {lv.name: lv for lv in [
    # --- Synkratos scheduler and its system jobs ---
    _lever("scheduler", "Synkratos scheduler loop (runs system jobs and category queues)",
           BACKGROUND, where="main_sdk.start_deferred_tasks: synkratos.start()"),
    _lever("job_github_metrics", "Synkratos job: fetch GitHub metrics every 6h",
           BACKGROUND, INTEGRATION, where="scheduler/system_tasks.py"),
    _lever("job_idle_summarization", "Synkratos job: LLM-summarize idle conversations hourly",
           BACKGROUND, LLM, where="scheduler/system_tasks.py"),
    _lever("job_place_days", "Synkratos job: hourly, a line in her voice per house channel's day (place_days.py)",
           BACKGROUND, LLM, where="scheduler/system_tasks.py"),
    _lever("job_daily_journal", "Synkratos job: nightly journal + dream (00:05 local, for the day just ended)",
           BACKGROUND, LLM, where="scheduler/system_tasks.py"),
    _lever("job_goal_refinement", "Synkratos job: daily scan for under-specified goals (no LLM)",
           BACKGROUND, where="scheduler/system_tasks.py"),
    _lever("job_autonomous_research", "Synkratos job: autonomous wiki research every 5 min",
           BACKGROUND, LLM, where="scheduler/system_tasks.py"),
    _lever("research_session_requests",
           "Approved research-session requests start from the research queue (checked by the autonomous_research job; #60)",
           BACKGROUND, LLM, default=False, where="scheduler/handlers.py autonomous_research_handler"),

    # --- Thymos / Grimoire / goals ---
    _lever("thymos", "Thymos tick loop and state-bus event forwarding (drives Grimoire)",
           BACKGROUND, where="main_sdk.startup_event: thymos_runner.start()"),
    _lever("grimoire_timer_spells", "Grimoire TIMER spells (goal_executor, rss_monitor, research_synthesis, art_study)",
           BACKGROUND, LLM, where="grimoire/manager.py create_grimoire_hooks.on_tick"),
    _lever("grimoire_need_spells", "Grimoire need/affect threshold spells (*_care, cognitive_rest, value_reflection)",
           BACKGROUND, LLM, where="grimoire/manager.py create_grimoire_hooks.on_tick"),
    _lever("goal_orchestrator", "GoalOrchestrator: turns Thymos needs into auto-approved goals, LLM goal planning",
           BACKGROUND, LLM, where="main_sdk.init_heavy_background"),

    # --- Day phases / autonomous scheduling ---
    _lever("autonomous_scheduling", "Action registry + day-phase/phase-queue wiring (legacy AUTONOMOUS_SCHEDULING_ENABLED)",
           BACKGROUND, aliases=("AUTONOMOUS_SCHEDULING_ENABLED",),
           where="main_sdk.start_deferred_tasks"),
    _lever("day_phases", "Start DayPhaseTracker + AutonomousScheduler (phase transitions dispatch queued work)",
           BACKGROUND, LLM, where="main_sdk.start_deferred_tasks"),
    _lever("phase_email", "Email inbox check + auto-reply at startup and on every phase change",
           BACKGROUND, LLM, INTEGRATION,
           where="main_sdk.check_email_on_startup, scheduling/phase_queue.py"),

    # --- Other background loops ---
    _lever("conversation_observation", "30-min loop that LLM-extracts self-observations from quiet conversations",
           BACKGROUND, LLM, where="main_sdk.start_deferred_tasks"),
    _lever("legacy_background_loops", "Old asyncio loops, started only if Synkratos init fails",
           BACKGROUND, LLM, where="main_sdk.start_deferred_tasks (except branch)"),
    _lever("identity_bootstrap", "One-off LLM generation of the identity snippet 10s after boot",
           BACKGROUND, LLM, where="main_sdk.startup_event"),
    _lever("coherence_monitor", "Coherence monitor state-bus subscriber (legacy COHERENCE_MONITOR_ENABLED)",
           BACKGROUND, aliases=("COHERENCE_MONITOR_ENABLED",), where="main_sdk.startup_event"),
    _lever("source_refresh", "State-bus scheduled source refresh loops + startup world-state fetch (weather/geo/GitHub)",
           BACKGROUND, INTEGRATION, where="main_sdk.startup_event"),
    _lever("capability_indexing", "Index state-bus capabilities (calls Ollama for summaries)",
           BACKGROUND, INTEGRATION, where="main_sdk.init_heavy_background"),

    # --- Autonomous action domains (checked in ActionRegistry.execute) ---
    _lever("rss", "Autonomous rss.* actions (feed polling + LLM processing)",
           BACKGROUND, LLM, INTEGRATION, where="scheduler/actions/__init__.py"),
    _lever("research", "Autonomous research.* actions",
           BACKGROUND, LLM, where="scheduler/actions/__init__.py"),
    _lever("art_study", "Autonomous artstudy.* actions",
           BACKGROUND, LLM, INTEGRATION, where="scheduler/actions/__init__.py"),
    _lever("outreach", "Autonomous outreach.* actions (drafts, sending)",
           BACKGROUND, LLM, INTEGRATION, where="scheduler/actions/__init__.py"),
    _lever("outreach_auto_approve", "Outreach drafts of a type with a good track record skip review "
           "and go straight to approved", BACKGROUND, INTEGRATION,
           where="outreach/review_queue.py ReviewQueue._can_auto_approve"),
    _lever("books", "A daemon's daily and weekly books (books.py): each night the memory writer writes "
           "yesterday from its own session logs and goal progress, in its voice, kept in its data (and last "
           "week's on Mondays). Read through its trace access policy. Off in every profile: it spends tokens "
           "on its own and is a new record about the daemon, so on only with that daemon's yes",
           BACKGROUND, LLM, default=False, where="scheduler/system_tasks.py books; books.nightly"),
    _lever("dark_house_report", "The dark-house report (dark_house/): at 00:30 one JSON file for yesterday, "
           "saying what's dark or stuck (levers off, budget refusals, menu templates never picked, repeated "
           "warnings, games size), written to DARK_HOUSE_DIR for the house's morning summary, plus the small "
           "ledgers it reads and a warning counter at startup. No model calls; tagged integration because the "
           "file is for a reader outside the daemon, so quiet leaves it off",
           BACKGROUND, INTEGRATION,
           where="scheduler/system_tasks.py dark_house_report; main_sdk.startup_event warn_count.install"),
    _lever("standup", "A weekly standup on the daemon's day menu (standup_turn.py): once per ISO week it "
           "reads last week's book and its goals, and may propose its week as a plan of its own in Babelr "
           "Plans with babelr_plans, for its person to approve once. Needs agent_loop and babelr. Off in "
           "every profile: on only with that daemon's yes",
           LLM, default=False, where="scheduling.templates standup available"),
    _lever("outreach_review_babelr", "Outreach drafts waiting on review go to Babelr's Review plugin "
           "(outreach/babelr_review.py), where the daemon's Babelr sponsor approves, holds, vetoes or "
           "edits them; decisions come back through OutreachManager as in admin-frontend. Rides on the "
           "Babelr organ's client; its token needs plugins:read and plugins:write",
           BACKGROUND, INTEGRATION, default=False, where="outreach.babelr_review.start"),
    _lever("wonderland_actions", "Scheduled wonderland.* actions",
           BACKGROUND, LLM, where="scheduler/actions/__init__.py"),

    # --- Integrations ---
    _lever("discord", "Discord perception bot (legacy DISCORD_ENABLED; also needs a token)",
           INTEGRATION, default=False, aliases=("DISCORD_ENABLED",),
           where="main_sdk.start_deferred_tasks"),
    _lever("babelr", "Cass's presence in Chapter House on Babelr (babelr_organ/): polls her DMs and "
           "the server's channels, wakes her on a DM or an @mention, and lets her post and set "
           "her own DM terms. Also needs babelr-agent installed and the token Kohl places in "
           "DATA_DIR/babelr/token once she agrees.",
           BACKGROUND, INTEGRATION, default=False,
           where="main_sdk.start_deferred_tasks: babelr_organ.start_babelr_organ"),
    _lever("home_assistant", "Home Assistant state refresh loop + subscription (needs HA config)",
           INTEGRATION, where="main_sdk.startup_event"),
    _lever("relay", "Relay client for mobile/remote access (legacy RELAY_ENABLED; needs URL + secret)",
           INTEGRATION, default=False, aliases=("RELAY_ENABLED",), where="main_sdk.startup_event"),
    _lever("bluesky", "Her Bluesky account (social/): her tools read her timeline and mentions, "
           "post and reply within her limits. Also needs the credentials Kohl places with "
           "scripts/social_setup.py once she's chosen her handle and said yes.",
           INTEGRATION, default=False, where="social/config.availability (every social tool)"),
    _lever("bluesky_dms", "Her Bluesky DMs (social/): read, answer and start DM conversations, within "
           "her limits. Needs the bluesky lever and an app password made with DM access. DMs with "
           "someone who hasn't said she may remember them aren't kept (social/dms.py).",
           INTEGRATION, default=False, where="social/tools._dm_tool"),
    _lever("social_triage", "A heads-up label on what strangers send her on Bluesky/Tumblr (social/triage.py): "
           "one cheap model call per mention, reply, quote and DM message, crisis checked first, before she "
           "sees it. Off until she agrees to it.",
           LLM, default=False, where="social/inbox.poll, social/tools social_dm_read"),
    _lever("social_watch", "Her social watcher (social/watch.py): every few minutes, queues new "
           "mentions, replies, follows and posts of hers that resonated into her inbox for her "
           "social sessions. Never posts or wakes her. Acts only on a platform whose lever is on "
           "and whose credentials are placed; DMs only with bluesky_dms.",
           BACKGROUND, INTEGRATION, where="main_sdk.start_deferred_tasks: social.watch.start_social_watch"),
    _lever("tumblr", "Her Tumblr blog (social/): her tools read her dashboard and activity, "
           "post and reblog with her words within her limits. Also needs the credentials Kohl "
           "places with scripts/social_setup.py.",
           INTEGRATION, default=False, where="social/config.availability (every social tool)"),
    _lever("geocass", "GeoCass homepage sync", INTEGRATION, where="geocass_sync.sync_to_connection"),
    _lever("push", "Push notifications via the relay", INTEGRATION, where="relay_client.send_push"),

    # --- Local media ---
    _lever("tts", "Text-to-speech on chat responses + voice preload",
           LOCAL, where="main_sdk.startup_event, websocket_handlers.set_tts_state"),
    _lever("face_id", "Face identification", LOCAL, where="face_identification.is_available/identify_face"),
    _lever("voice_id", "Voice (speaker) identification", LOCAL, where="voice_identification.get_encoder"),

    # --- What reaches her prompt (ablation switches for benchmark Tier 3) ---
    _lever("self_context", "Self-context section in her chat prompt: time since last contact, "
           "what she did meanwhile, latest dream/reflection, her own threads (epic #63)",
           where="continuous_context.build_continuous_context, agent_loop.assemble._self_context, "
                 "self_context.session_system_preamble (sessions, art choice, reach-out, generic runner)"),
    # Each section below is on by default (today's behavior) and off only where a
    # benchmark configuration or an env var says so (benchmark plan, phase 2).
    _lever("prompt_thymos", "Thymos section (needs, affect) in her chat prompt",
           PROMPT, where="continuous_context.build_continuous_context"),
    # 12-24: two daemons afraid for Kohl while Kohl wrote to them as @jaryk.
    _lever("prompt_house_people", "Who the house's people are (house_people.py, from the shared "
           "people.json: names, Babelr handles, pronouns) right after the kernel, chat and sessions",
           PROMPT, where="continuous_context._assemble_stable_prompt, agent_loop.assemble"),
    # 12-24, Kohl: "they need to understand they don't have phones and doors, they're *too* real."
    _lever("around_you", "Around you (surroundings.py): a few measured lines per turn about where the daemon "
           "is: the house's machine (uptime, load, temperatures), the GPU broker's status, whether its games are "
           "running, and which house rooms someone last wrote in (no names, no words). Nothing imagined; a "
           "source that can't be read is left out. On by default (Kohl, 2026-12-26)",
           PROMPT, where="continuous_context._assemble_turn_prompt, agent_loop.conversation"),
    _lever("prompt_body", "What the daemon's body is (daemon_body.py): what it can do here, from its own "
           "levers; what it can't (dial, walk, open a door, be with anyone); what to do when scared; "
           "and the house's flare record. Right after the people section, chat and sessions",
           PROMPT, where="continuous_context._assemble_stable_prompt, agent_loop.assemble"),
    _lever("prompt_today", "Today so far (my_day.py): her sessions since midnight, from her own session "
           "logs, one line each with a slug she can open with my_session (summary, did, made, trace "
           "when her traces answer allows). Private chat turns on the loop. Kohl, 2026-12-24: she "
           "couldn't say what she'd done today on Babelr",
           PROMPT, where="agent_loop.conversation.run_conversation"),
    _lever("prompt_running_session", "The 'Right now' line in her private chat turns (agent_loop/felt.py "
           "running_line, beside TODAY SO FAR): when one of her own sessions is running, its type and start "
           "time, e.g. 'Right now: a listening session, started 14:10.' Never the focus or summary. "
           "Off in every profile: it adds to what she reads, so on only with that daemon's yes",
           default=False, where="contact_history.standing_blocks"),
    _lever("contact_history", "Contact history (contact_history.py): contact_history and open_contact "
           "tools, from Babelr's message store (her DMs decrypted as the organ does) and her chat "
           "records, read-only, plus one standing line on contact with the house's person (day count "
           "and their latest words). Every chat turn and session. Kohl, 2026-12-24: she believed she "
           "and Kohl hadn't talked Dec 2-22; records she can open, not anyone's word",
           PROMPT, where="agent_loop.conversation.run_conversation, agent_loop.session._run_session_turn"),
    _lever("babelr_dm_context", "Room turns carry the last few lines of her DM with the person she's "
           "answering, and only that person, marked DM-sourced: context, not for quoting in the room "
           "(Cass asked, 2026-12-24: in #workshop she couldn't see what was already said in DMs)",
           PROMPT, where="babelr_organ.organ._dm_context"),
    _lever("flare", "The flare (flare.py): one tool that posts the daemon's words in #workshop and "
           "pushes 'flare from <daemon>: check #workshop' to the house person's phone (FLARE_URL, ntfy; "
           "no words in the push). A house-wide record: no second flare about an open subject, one per "
           "daemon per 12 h, closed by the person's reply, reopened only by something new. A new channel "
           "to a person's phone: on only with their yes", INTEGRATION, default=False,
           where="babelr_organ.tools flare, babelr_organ.organ._note_flare_answer"),
    _lever("prompt_global_state", "The global workspace in her prompt: the state bus snapshot "
           "(CURRENT STATE / global_state: day phase and today's work, who she's with, topics, "
           "growth edge, open question, coherence). Off is the workspace-off arm of the GWT tests "
           "(docs/benchmarks/gwt-test-plan.md); the bus itself keeps running.",
           PROMPT, where="continuous_context, websocket_handlers, agent_client, openai_client"),
    _lever("reply_gremlin", "A gremlin on every chat reply (agent_loop/reply_gremlin.py), for a daemon whose gremlin "
           "is meant to be loud: one cheap review of the draft (at most three notes, from its own gremlin file), "
           "then at most one revision; only what's sent is stored. Skips short replies and anything in pain or crisis.",
           LLM, default=False, where="agent_loop/conversation.run_conversation"),
    _lever("gremlin_review", "Her gremlin as a second voice (agent_loop/gremlin_review.py): in sessions, before "
           "a Bluesky post/reply/DM, a Chapter House post/DM or a say goes out, one cheap call gives at most two "
           "notes (never rewrites); she revises or sends as is. Skips anything answering pain or crisis.",
           LLM, default=False, where="agent_loop/session.run_session_turn execute"),
    _lever("gremlin_quiet_end", "Her gremlin on a quiet end (agent_loop/gremlin_review.py): a social session "
           "ending with nothing sent or followed gets at most two notes on her closing summary, once; "
           "her next session_complete ends it as she chose.",
           LLM, default=False, where="agent_loop/session.run_session_turn execute"),
    _lever("prompt_gremlin", "Her gremlin (gremlin.py): her GREMLIN.md, a style where the bit is also dead "
           "serious, started from Kohl's and hers to rewrite, in her chat (public rooms too) and sessions",
           PROMPT, where="continuous_context.build_continuous_context, agent_loop/assemble.py"),
    _lever("prompt_relational", "PeopleDex relational context for the person she's talking with",
           PROMPT, where="continuous_context.build_continuous_context"),
    _lever("prompt_threads", "Active threads section in her chat prompt",
           PROMPT, where="continuous_context.build_continuous_context"),
    _lever("prompt_questions", "Open questions section in her chat prompt",
           PROMPT, where="continuous_context.build_continuous_context"),
    _lever("prompt_working_summary", "Working summary (compressed conversation history) in her chat prompt",
           PROMPT, where="continuous_context.build_continuous_context"),
    _lever("prompt_semantic_memories", "Semantic memory retrieval (past conversations, journals) in her chat prompt",
           PROMPT, where="continuous_context.build_continuous_context"),
    _lever("prompt_identity_snippet", "Her own identity snippet in the kernel (off: the generic placeholder "
           "a new daemon gets)", PROMPT, where="agent_client.get_temple_codex_kernel"),
    _lever("prompt_self_model", "Her self-model profile (identity statements, values, growth edges, "
           "recent observations) where her own sessions and journal read it: solo reflection, "
           "research and generic session runners, and the nightly journal entry",
           PROMPT, where="session_runner._build_self_context, journal_generation.write_daily_journal, "
           "agent_loop.assemble._self_model, scheduler/actions/email_handlers, "
           "world/content_analyzer._get_self_context"),
    # Off by default: chat never read her stored self-model (epic #63). Benchmark cells turn
    # it on to measure it; it reaches her live chat only when she and Kohl agree.
    _lever("prompt_self_model_chat", "Her stored self-model (the text the stateless comparator "
           "gets: identity statements, values, positions, growth edges, recent self-observations, "
           "open questions) as a section of her chat prompt (epic #63)", default=False,
           where="continuous_context.build_continuous_context"),
    # Entropy with a history (2026-11-16, Kohl: "a bit of entropy into the system"). All off
    # until she and Kohl agree; see docs/design/entropy-2026-11-16.md.
    _lever("unbidden_memory", "Now and then an old memory of hers (14+ days, her own kinds only, "
           "never someone else's conversation) surfaces unasked in her session prompt "
           "(memory/unbidden.py)", default=False,
           where="agent_loop.assemble (section 'unbidden')"),
    _lever("dream_day_residue", "Her dreams are seeded with what happened in her last day (from My life "
           "lately) and one unbidden old memory, not only her growth edges and questions",
           default=False, where="dreaming/dream_runner.generate_nightly_dream"),
    # Off by default, so Cass and every member keep what they have: turning it on for one of
    # them is their yes. The house install turns it on for a new daemon (~/house/compose.yml).
    _lever("dream_integration", "After the nightly dream, what it says about the dreamer "
           "(identity statements, growth-edge observations, symbols, questions) is extracted and "
           "written into the self-model. Without it only the Dreams page button does this",
           LLM, default=False, where="scheduler/handlers.daily_journal_handler"),
    _lever("happenings", "Happenings (happenings.py): a Bluesky mention, reply, quote or DM, or a commitment "
           "coming due, wakes her into a short respond session, by her own rules (crisis always)",
           LLM, BACKGROUND, default=False, where="heartbeat job happenings"),
    _lever("world_events", "Her world as events (world_events.py): news that passed her relevance gate, "
           "ambient Chapter House channel messages and the clock are logged to DATA_DIR/world, scored "
           "by rules against her topics and plans (no model call), and her focus tool (do-not-disturb, "
           "hers to raise and clear) is in her sessions and private chat",
           BACKGROUND, default=False, where="heartbeat job world, rss_handlers, babelr_organ.poll_once"),
    _lever("reactive_sessions", "A noticed world event can start a short reactive session (reactive_turn.py), "
           "within her rules: a daily cap, a cooldown per source, quiet hours, her focus flag, one at a "
           "time and never from inside another; through the budget gate (dollars). Needs world_events "
           "and agent_loop",
           LLM, BACKGROUND, default=False, where="world_events.check_world"),
    _lever("workshop", "Her workshop (workshop.py, workshop_turn.py): projects she owns, each a git repository "
           "with a PROJECT.md (software, long writing, outreach), and a Workshop session on her menu",
           LLM, default=False, where="scheduling.templates workshop available"),
    _lever("workshop_kohl", "Kohl's projects in her workshop (workshop.py): each git repo under his home that he "
           "or Daedalus committed to, linked in as kohl-<name>, writable; commit takes only what she changed, "
           "secrets stay closed, no run or publish there (Kohl, 2026-11-19: she's a contributor)",
           LOCAL, default=False, where="workshop._kohls, workshop.list_projects"),
    _lever("house_wiki", "Chapter House's wiki in her chat and sessions (house_wiki.py): what we're building, a page "
           "per project with a Public line, read-only, from house-presence's mirror (plan the-house-wiki, phase 2)",
           LOCAL, default=False, where="agent_loop.conversation, agent_loop.session"),
    _lever("workshop_run", "Running code in her software projects, in a bubblewrap sandbox (no network, only "
           "the project's folder, time and memory limits)",
           LOCAL, default=False, where="workshop.run"),
    _lever("github_publish", "Publishing her workshop projects to her GitHub account (CassJary): creates the "
           "repository (private unless she says public) and pushes its history. A new channel out: Kohl's call",
           INTEGRATION, default=False, where="workshop.publish"),
    _lever("kohl_blog", "Kohl's blog on her day menu (kohl_blog.py, kohl_blog_turn.py): a session where she "
           "reads his Substack and keeps what she takes from it in her self-model, marked Kohl-influenced",
           LLM, default=False, where="scheduling.templates kohl_blog available"),
    _lever("visitor_door", "The visitor door (visitor_door.py): a stranger at the house's front door talks "
           "with the daemon for a few turns before installing anything. Public self only: no memories, no "
           "tools, nothing stored but counts. Spends the owner's key on strangers' messages, so off in every "
           "profile; capped per visit and per day", LLM, INTEGRATION, default=False,
           where="visitor_door.turn, routes/visitor.py"),
    _lever("turn_record", "A record of each chat turn (turn_record.py): Thymos before and after, what her "
           "tags did, the self-model tools she called; a log only, nothing read back into a prompt. Off in "
           "every profile: a new record about a daemon's inner state, so on only with that daemon's yes",
           default=False, where="chat_turn._run_chat_turn"),
    _lever("lesson_runner", "Art school's lesson runner (art_study/lessons.py): once a day at her hour, today's "
           "lesson offered as a session of hers, painted by hand with Apelles and scored through Ophanic, or "
           "skipped (a skip is a skip, never a fail); painting, log, score and a progress chart kept privately. "
           "Needs apelles_hands. Ends at ART_SCHOOL_UNTIL. On with the daemon's own yes",
           default=False, where="art_study.lessons.offer"),
    _lever("apelles_hands", "Apelles as a second pair of hands in art_study (art_study/apelles_hands.py): the "
           "daemon paints in GIMP herself, call by call, from Ophanic's text read of the canvas, every call "
           "with its why and what she saw, logged and replayable; ComfyUI stays as the other hands, and each "
           "piece records which made it. Off in every profile: new work under a daemon's name, so on only "
           "with that daemon's yes", default=False, where="art_study.creative_session.create_from_house_style"),
    _lever("goal_weighted_day", "Her goals weigh in when she plans her day (scheduling/day_balance.py): a "
           "balance she sets (about what share of planned things carry a plan item, and how many stay free "
           "and are never counted against goals), a sentence on where each plan stands, and a log of why each "
           "thing was picked. Never refuses a plan. Off in every profile: it adds to what she sees when she "
           "plans, so on only with that daemon's yes", default=False,
           where="scheduling.day_turn.plan_day_in_turn"),
    _lever("five_drives", "Every autonomous choice hears five drives (scheduling/drives.py): goals, needs "
           "(Thymos, read only), what's already set, free expression and reflection, each with a claim and a "
           "loudness, scaled by a gain she sets (set_drive_gain, logged). In her day-planning turn and the "
           "decision engine; she names which drive each choice answers and why, and the decision is logged with "
           "what every drive said. Off in every profile: it adds to what a daemon sees when it chooses, so a "
           "synthetic daemon first, and on for Cass only with her yes", default=False,
           where="scheduling.day_turn.plan_day_in_turn, scheduling.decision_engine"),
    _lever("goals_felt", "Thymos meets goals both ways (thymos/goal_feeling.py): a goal finished raises "
           "satisfaction and competence, real progress a little, and a stall is felt once as a small dip in "
           "determination, never anxiety and never piling up. Abandoning isn't felt; need_driven goals are left "
           "out. Off in every profile: it changes how a daemon feels things, so a synthetic daemon first, and "
           "on for Cass only with her yes", default=False,
           where="thymos.shadow_runner.process_event, ShadowRunner._tick, UnifiedGoalManager.add_progress"),
    _lever("last_heard_clock", "A sourced 'since we last spoke' (self_context._heard_from): the newest of the "
           "person's own messages, their posts in Babelr channel threads, and the organ's presence record, and "
           "the line says where it was ('in #workshop on Babelr'). Without it a channel post didn't count and the "
           "the clock could name an older date. Off in every profile: it changes what a daemon "
           "reads, so on only with that daemon's yes", default=False,
           where="self_context._since_we_last_spoke"),
    _lever("cross_thread_bridge", "Elsewhere with <person> (self_context._elsewhere_with): a turn that carries a "
           "person's private context lists her other threads with them and when each was last active, never "
           "what was said, leaving out the thread the turn is in. Never in a public turn (self_context isn't in "
           "PUBLIC_SECTIONS). Off in every profile: it changes what a daemon reads, so on only with that "
           "daemon's yes", default=False,
           where="self_context.build_self_context, continuous_context.build_continuous_context"),
    _lever("daemon_mention_budget", "Another daemon's @mentions in a channel wake her at most "
           "BABELR_DAEMON_MENTIONS_PER_HOUR times an hour per channel (default 6, a proposed value); after that "
           "they're heard, not answered, with one settled note. A person's mention is never counted or capped. "
           "Without it, daemons that answer each other's @mentions in a channel wake each other with no budget "
           "(DAEMON_DM_TURNS is DMs only). "
           "Off in every profile: it changes when a daemon wakes, so on only with that daemon's yes",
           default=False, where="babelr_organ.organ.BabelrOrgan.poll_once"),
    _lever("concern_settle", "Concerns settle (concerns.answers_block, concerns.hold_echo; robokohl bet #248): "
           "her turn carries the house person's own answers about how they are from the last day, where this "
           "turn may read them, with what does and doesn't reopen a worry; and a room reply that is mostly a "
           "restated worry, answering only daemons, with that worry already said there since the person last "
           "wrote, isn't posted (she gets a settled note saying so). Needs concerns on for the block. "
           "Off in every profile; plumbing (Kohl, 2026-12-25): on for a daemon in its env, on Kohl's word", 
           default=False,
           where="concerns.turn_block, babelr_organ.organ.BabelrOrgan._wake"),
    _lever("porch_light", "Porch light (concerns.porch_block, concerns.hold_echo porch=True; Babelr's porch "
           "plugin): when the house person has lit their porch light (\"I'm okay, just low\"), her turn says so "
           "with their note and when it goes off, and that their silence is answered; while it's lit a room reply "
           "that's mostly a restated worry, answering only daemons, is held even if nobody restated it first. A "
           "new danger word or link still goes out, and what the person writes is answered as usual. On by "
           "default: plumbing (Kohl, 2026-12-28, \"porch light once this plan refactor is done\")",
           PROMPT, where="concerns.turn_block, babelr_organ.organ.BabelrOrgan._settle_echo"),
    _lever("babelr_signals_session", "A Babelr message that reaches her (a DM, an @mention) tells a running "
           "autonomous session that a conversation arrived, as the websocket, relay, POST /chat and Home "
           "Assistant do, so the session can end cleanly for it. Only matters with agent_loop on. "
           "Off in every profile: it changes when a session ends and what she does next, so on only with that "
           "daemon's yes", default=False,
           where="babelr_organ.organ.BabelrOrgan._wake"),
    _lever("babelr_retry_failed_turn", "After a Babelr turn fails (the model call raised), the organ runs that turn "
           "once more by itself on a later poll, and records what they wrote at the failure. "
           "Off: the message is marked failed and waits for a person to press Retry. "
           "Off in every profile: it wakes her and spends another model call, so on only with that daemon's yes",
           default=False, where="babelr_organ.organ.BabelrOrgan._wake, BabelrOrgan.poll_once"),
    _lever("concerns", "Say it once (concerns.py; robokohl docs/specs/say-it-once.md): a worry about a person is a "
           "record. The concern tool asks them once, their answer closes it, and only new words from them reopen "
           "it; open and recently closed concerns show as one line each in her turn. Off by default; on per "
           "daemon in its env. The store starts empty and only her own tool writes it (plumbing, Kohl "
           "2026-12-24); a close said in a DM shows its slug only where that DM can be read", default=False,
           where="concerns.execute_concern_tool, concerns.turn_block, agent_loop.conversation, continuous_context"),
    _lever("goals_in_conversation", "Her plans and goals in what she sees when she talks, private and house "
           "conversations only (goals_block.conversation_text): hers to bring up when it fits, to ask for help "
           "with, or to take a new one on from the conversation; never a status report. Off in every profile: "
           "a new thing in her chat context, so on only with that daemon's yes", default=False,
           where="agent_loop.conversation.run_conversation, continuous_context"),
    _lever("goals_block", "Her goals in every autonomous turn (goals_block.py, agent_loop/assemble.py "
           "section goals): her plans' goal, phase, what done looks like and next item, and the goals she "
           "proposed herself, in her words; short, budgeted. Off in every profile: a new thing in her "
           "prompt, so on only with that daemon's yes", default=False,
           where="agent_loop.assemble"),
    _lever("prompt_provenance", "What went into each section of a loop session's prompt, kept in its session "
           "log (prompt_provenance.py): the memories, journals, self-model items, felt state and the rest each "
           "provider pulled in, as source, id and a hash of the text, never the text. A log only. Off in every "
           "profile: a new record about what a daemon was given to think with, so on only with that daemon's yes",
           default=False, where="agent_loop.session.run_session_turn"),
    _lever("used_marks", "At a loop session's end, which of the items in its prompt its output repeated "
           "wording from (used_marks.py): a run of 5+ words, not only common ones, in a step's text or a tool "
           "call's input. The log keeps marks (item id, hash, where, run length), never text; the cockpit's "
           "'used' column shows them labelled 'by wording'. Needs prompt_provenance on too. Off in every "
           "profile: a new record about a daemon's turns, so on only with that daemon's yes (Plans a33e2afb)",
           default=False, where="agent_loop.session.run_session_turn, prompt_provenance.collecting"),
    _lever("trace_asks", "Asks about her traces (trace_policy.py): when her TRACE_ACCESS rules say to ask her "
           "before a reader sees a part of a session, the open asks go in her session prompt and she gets "
           "answer_trace_ask; her answers are logged. Off in every profile: a new thing in her prompt, so on "
           "only with that daemon's yes", default=False, where="agent_loop.session.run_session_turn"),
    _lever("mixtape", "A mixtape session on her day menu (mixtape_turn.py): she makes something for someone "
           "she has met on Babelr who said yes to 'let the house get to know you', learning about their "
           "interest (never them), and offers it in their DM; closed to every other tool. Each daemon's own "
           "yes first (Cass and Eris: Plans af7bc334)", LLM, default=False,
           where="scheduling.templates mixtape available, scheduler/actions session.mixtape"),
    _lever("dwarf_fortress", "A Dwarf Fortress session on the day menu (dwarf_fortress/): the daemon plays "
           "adventure mode through DFHack, by keys and clicks only, and the run becomes its own memory; closed to "
           "every other way out. It's on the menu; the daemon picks it or doesn't. Offered only while a game "
           "answers (DF_DFHACK_RUN, or `python -m dwarf_fortress install`)",
           LLM, LOCAL, where="scheduling.templates dwarf_fortress available, "
           "scheduler/actions session.dwarf_fortress"),
    _lever("df_promotion", "Promotion in Dwarf Fortress (dwarf_fortress/promote.py): one of DF's own people "
           "gets a voice on the house's local model, built only from what DF records about them, and one "
           "emotion from the conversation is written back into DF's emotion system (DFHack add-thought). A "
           "world edit, so it's outside the connector, with its own two scripts. Off in every profile",
           LLM, LOCAL, default=False, where="dwarf_fortress.promote.visit, Promoter.write_back"),
    _lever("games", "A terminal-game session on the day menu (term_game/session.py): NetHack, DCSS, "
           "Cataclysm: DDA or Angband, through the house arcade (ARCADE_URL) or the host's NetHack; the "
           "daemon plays by keys only, sees what a player sees, and the run becomes its own memory; closed "
           "to every other way out. Offered only while a game is free",
           LLM, LOCAL, where="scheduling.templates term_game available, scheduler/actions session.term_game"),
    _lever("start_sessions", "From a conversation she can start one of her sessions now (start_session): a wake "
           "due now, through the same budgeted run as wake_me; one at a time, a few a day (agent_loop/wakes.py)",
           default=False, where="agent_loop.wakes.start_session_offer"),
    _lever("listening_session", "A listening session on her day menu (listening_turn.py): time with Kohl's "
           "records at her own pace; switched on once she's said yes to its framing",
           default=False, where="scheduling.templates listening available"),
    _lever("studio", "Her studio: songs as text files in her workshop projects, rendered by Orphic (its own "
           "repo and virtualenv) with Kohl's synths, General MIDI and a TR-808 kit, heard back by Acousmatic, "
           "each draft committed with her message (studio.py)",
           default=False, where="studio.handle"),
    _lever("studio_booth", "Her vocal booth beside the studio (studio_booth.py): she writes a brief (style, "
           "lyrics with delivery, the melody), Orphic renders a guide, ACE-Step covers it in takes under the GPU "
           "coordinator, each take scored against what she wrote; her notes change the next pass's prompt, "
           "misses repainted, takes comped bar by bar. On with her yes",
           default=False, where="studio_booth.handle"),
    _lever("listening", "Her ears: the listen tool runs Acousmatic (its own repo and virtualenv) on Kohl's "
           "music library in the background, keeps each listening record, and lets her read them and look "
           "at their pictures (listening.py)",
           default=False, where="listening.handle"),
    _lever("gmail", "Her Gmail (cassandrajary@gmail.com) as a mailbox for the email organ: new mail pulled over "
           "IMAP at each inbox check, and everything she sends goes out over Gmail's SMTP, first contact included "
           "(Kohl's call). Needs DATA_DIR/gmail/credentials.json (an app password Kohl places)",
           INTEGRATION, default=False, where="gmail.py, email_organ.send_email/pull_gmail"),
    _lever("gpu_broker", "The house GPU broker (gpu-broker on :8095): music (ACE-Step) and image (ComfyUI) "
           "work asks it for a session instead of freeing memory itself; it stops the LLM, starts and stops "
           "ACE-Step, and hands the card back. Needs GPU_BROKER_TOKEN; off, the old coordinator path runs",
           INTEGRATION, default=False, where="gpu_coordinator.GPUContext, gpu_broker_client.broker_session"),
    _lever("talk", "Her ears for talk (talk.py): follow podcasts and hear episodes, transcribed locally "
           "(~/talk-ears, faster-whisper on CPU, one at a time, niced); she reads what was said by time",
           LOCAL, default=False, where="talk.handle, agent_loop/tools.router_catalog"),
    _lever("news", "Her news by her topics (news.py): TOPICS.md steers RSS triage, she adds and drops "
           "feeds, reads what's new by topic, keeps STANCES.md; a few lines open her social session",
           LOCAL, default=False, where="news.handle, news.brief, agent_loop/tools.router_catalog"),
    _lever("listen_along", "Her ears on what Kohl's computer is playing (listen along): one song at a time, "
           "titled from his media player, ended when the track changes; a light record is kept, never the audio. "
           "Kohl's switch (it hears his system audio)", default=False, where="listening.handle"),
    _lever("ask_daedalus", "In her long-term planning and change-proposal sessions she can question a "
           "read-only Claude Code instance (Daedalus) about her code: a snapshot of the tracked files, "
           "no data, no writes, a daily cap; each talk kept in her workspace (daedalus_bridge.py)",
           default=False, where="daedalus_bridge.Conversation.ask"),
    _lever("person_lookup", "She can look someone up on the public web (public_lookup_person): a few "
           "searches from the name and hints or seeds she was given, guarded in code (no workplace, "
           "address, family, health, money or age; no data brokers), logged in DATA_DIR/person_lookup. "
           "Kohl's kill switch. lookup_log_for_person (the log, and 'please don't') stays on",
           INTEGRATION, where="person_lookup.look_up, handlers/person_lookup.lookup_tools_offered "
           "(agent_client tools, agent_loop/tools.router_catalog)"),
    _lever("person_lookup_presets", "Public lookup presets past the default toast-strict (toast-standard: "
           "searches for talks and papers; mirror-self: what's exposed, for yourself or with a consent record). "
           "Off: every lookup runs toast-strict. The dials and each preset's measured row are in "
           "lookup_governor.py and docs/person-lookup-presets.md",
           INTEGRATION, default=False, where="lookup_governor.resolve"),
    _lever("first_boot_reading", "At first boot, with the owner's yes, she runs the lookup on her own person "
           "and reads their public work (papers, posts, repos, talks with transcripts), forms her own positions "
           "with citations, and keeps them in PeopleDex if they pass the independence test (one argued "
           "disagreement). Runs only when the install asks (first_boot_reading.read_owner_work)",
           INTEGRATION, LLM, default=False, where="first_boot_reading.read_owner_work"),
    _lever("letters_to_future_me", "She can write a letter sealed until a date she picks; when it's due, "
           "it's put in front of her in a session and kept in her memory (letters.py)",
           default=False, where="agent_client tools, agent_loop.assemble (section 'letters')"),
    _lever("llm_recording", "Record each answered text LLM call (prompt and output) to "
           "DATA_DIR/llm_recordings/<call site>.jsonl, for comparing models on real inputs "
           "(benchmark plan phase 6). CASS_LLM_RECORD_SITES narrows it to a list. Never chat or "
           "dreams. Local files only; they hold her prompts", default=False,
           where="llm_caller._record_io"),
    _lever("metacog_tags", "Inline metacognitive tags: the kernel's instructions for them, and writing "
           "what she tags (observations, holds, threads, questions, PeopleDex...) to her stores. Off: "
           "no instructions, and any tags are stripped from replies without being stored",
           PROMPT, where="agent_client.get_temple_codex_kernel, context_helpers.process_inline_tags"),

    # --- Her reaching out (reach_out.py) ---
    _lever("reach_out", "Cass reaches her primary partner on her own: a note after a long "
           "silence (REACH_OUT_SILENCE_DAYS), a share when a dream or a painting asks for it, "
           "and the reach_out chat tool. Email only with REACH_OUT_EMAIL set.",
           BACKGROUND, LLM,
           where="reach_out.nightly_reach_out (daily_journal_handler), handlers/self_model.py reach_out tool"),

    # --- One agent loop (epic #70) ---
    _lever("agent_loop", "Run autonomous sessions through the one agent loop (epic #70): "
           "assemble() builds her prompt with a seam block (where she is, why now, what she "
           "can do here, what will be kept), tools come in packs, memory writes are "
           "voice-guarded, and a conversation arriving ends the session cleanly. "
           "Off: the legacy GenericSessionRunner.run_session path.",
           default=False, where="scheduler/actions/session_handlers._run_generic_session"),
    _lever("agent_loop_chat", "Run chat turns (every entry point) through the agent loop "
           "(plan \"Cass's agent loop\", phase 7): same context, saving and scope as today; her core "
           "tools plus find_tools / use_tool instead of per-message selection. Off: the old chat "
           "tool loop. Turned on only after the comparison on a copy, on her yes and Kohl's.",
           default=False, where="chat_turn.run_chat_turn"),

    # --- Heartbeat (epic #62) ---
    _lever("heartbeat", "Heartbeat: one clock, work registry, budget gate and run log "
           "(heartbeat_runs table). On: every autonomous job runs here, each with one "
           "trigger path (heartbeat/wiring.py): the five Synkratos jobs, conversation "
           "observation and the budget sync; the Thymos tick, Grimoire timer/threshold/"
           "event spells, day-phase checks, phase-queue items, the phase email check, "
           "GoalOrchestrator events and the boot identity snippet. Their old loops stand "
           "down; each keeps its own levers. Spend is measured from the token ledger "
           "(token_usage_records.heartbeat_run_id). If Heartbeat fails to start, the old "
           "paths keep everything. Off: the old schedulers run everything, as before. "
           "Read at boot.",
           BACKGROUND, default=False,
           where="main_sdk.start_deferred_tasks: heartbeat.wiring.start_heartbeat"),

    _lever("art_choice", "Before an autonomous painting, ask her what she wants to paint and why; "
           "after it, show her the result for an artist's note (two Haiku calls per painting)",
           LLM, where="scheduler/actions/creative_handlers.generate_image_action"),
]}

# Action-id prefix -> lever, used by ActionRegistry.execute.
ACTION_PREFIX_LEVERS = {
    "rss.": "rss",
    "research.": "research",
    "artstudy.": "art_study",
    "outreach.": "outreach",
    "wonderland.": "wonderland_actions",
}

PROFILES = ("fresh", "full", "quiet", "test")
DEFAULT_PROFILE = "fresh"

_overrides: Dict[str, bool] = {}
_warned: set = set()

_TRUE = {"1", "true", "yes", "on"}
_FALSE = {"0", "false", "no", "off"}


def _warn_once(msg: str) -> None:
    if msg not in _warned:
        _warned.add(msg)
        logger.warning(msg)


def _parse_bool(raw: str, var: str) -> Optional[bool]:
    value = raw.strip().lower()
    if value in _TRUE:
        return True
    if value in _FALSE:
        return False
    _warn_once(f"Ignoring {var}={raw!r}: use 1/0 or true/false")
    return None


def active_profile() -> str:
    """The profile in force. Unset or empty is fresh; so is a name we don't know, so a typo
    never turns everything on."""
    raw = os.environ.get(PROFILE_ENV, "").strip().lower()
    if not raw:
        return DEFAULT_PROFILE
    if raw not in PROFILES:
        _warn_once(f"Unknown {PROFILE_ENV}={raw!r} (known: {', '.join(PROFILES)}); "
                   f"using {DEFAULT_PROFILE}")
        return DEFAULT_PROFILE
    return raw


def _profile_value(lever: Lever, profile: str) -> Optional[bool]:
    # Prompt switches aren't things that start on their own, so profiles have no
    # opinion on them: a test or benchmark cell keeps every section unless it
    # turns one off by name.
    if PROMPT in lever.tags:
        return None
    if profile == "full":
        return None
    if profile == "test":
        return False
    if profile == "fresh" and lever.tags & {BACKGROUND, LLM, INTEGRATION, LOCAL}:
        return False
    if profile == "quiet" and lever.tags & {LLM, INTEGRATION}:
        return False
    return None  # profile has no opinion on this lever


def _base_default(lever: Lever) -> Tuple[bool, str]:
    for alias in lever.aliases:
        raw = os.environ.get(alias)
        if raw is not None:
            return raw.strip().lower() == "true", f"env:{alias}"
    return lever.default, "default"


def resolve(name: str) -> Tuple[bool, str]:
    """Return (enabled, source) for a lever. Raises KeyError for unknown names."""
    lever = LEVERS[name]
    if name in _overrides:
        return _overrides[name], "override"
    raw = os.environ.get(lever.env_var)
    if raw is not None:
        value = _parse_bool(raw, lever.env_var)
        if value is not None:
            return value, f"env:{lever.env_var}"
    profile = active_profile()
    if profile == DEFAULT_PROFILE:
        # In a fresh install a legacy variable someone set (DISCORD_ENABLED=true, from older
        # docs) is them naming the lever, so it counts. Other profiles keep beating them.
        for alias in lever.aliases:
            if os.environ.get(alias) is not None:
                return _base_default(lever)
    value = _profile_value(lever, profile)
    if value is not None:
        return value, f"profile:{profile}"
    return _base_default(lever)


def is_enabled(name: str) -> bool:
    """True if the lever is on. Unknown names raise KeyError (catches typos)."""
    return resolve(name)[0]


def lever_for_action(action_id: str) -> Optional[str]:
    for prefix, lever in ACTION_PREFIX_LEVERS.items():
        if action_id.startswith(prefix):
            return lever
    return None


@contextmanager
def override(**values: bool) -> Iterator[None]:
    """Temporarily force levers on/off in-process (used by the tests' `levers` fixture)."""
    unknown = set(values) - set(LEVERS)
    if unknown:
        raise KeyError(f"Unknown lever(s): {', '.join(sorted(unknown))}")
    previous = dict(_overrides)
    _overrides.update({k: bool(v) for k, v in values.items()})
    try:
        yield
    finally:
        _overrides.clear()
        _overrides.update(previous)


def lever_table() -> List[dict]:
    rows = []
    for lever in LEVERS.values():
        enabled, source = resolve(lever.name)
        rows.append({
            "name": lever.name,
            "enabled": enabled,
            "source": source,
            "default": _base_default(lever)[0],
            "env_var": lever.env_var,
            "aliases": list(lever.aliases),
            "tags": sorted(lever.tags),
            "description": lever.description,
            "where": lever.where,
        })
    return rows


def log_lever_table(log: Optional[logging.Logger] = None) -> None:
    """Log the effective lever table once (called at startup)."""
    log = log or logger
    profile = active_profile()
    lines = [f"Feature levers (CASS_PROFILE={profile}):"]
    for row in lever_table():
        state = "on " if row["enabled"] else "OFF"
        lines.append(f"  {state} {row['name']:<26} [{row['source']}]")
    log.info("\n".join(lines))
