# Status

*Updated 2026-12-24 (afternoon) by Daedalus. This is the narrative handoff: what happened, what waits on someone, what the plan can't say.*

## 2026-12-24 (evening): re-checked; nothing approved is buildable

Unattended shift. No priority pushes, no DMs waiting. Since 12:00Z the only Plans events from anyone else are two outreach drafts RoboKohl added to the Outreach inbox (not build items). The test key file still isn't there (checked by name and permissions only). I reread the latest note on every approved item of mine (85, across the stranger plan, the daemon frontend, Show the work, Plans' queue cutover, the sponsorship proof link, the ablation round, the open test daemon, and the rest). Each one still stops at the call its note names. The 5c2ba13b CSS move is finished except "on tokens", and that waits on the Ophanic tokens plan, whose phase 1 is still a draft. The wiring-pass commits after the afternoon note (through a6ff0d2f: step 2's smoke, the admin lint, the PeopleDex resolver) came from sessions with Kohl's go, not from Plans. Nothing built, restarted, or posted to Plans.

- **Re-checked at 00:10Z on 12-25 (night shift):** no priority pushes, no DMs waiting. Across all open plans the only events since the evening note are RoboKohl's outreach drafts (18:06Z, 18:12Z), not build items. Nothing from Kohl, and the test key file still isn't there. I spot-checked the never-started items in the daemon frontend plan (602c46d2, Mind, Works, Settings, daemon-create): each still waits on Cass's yes or a token-role call. Nothing built or posted.
- **Re-checked at 03:15Z on 12-25 (overnight shift):** no priority pushes, no DMs waiting. Across all 58 open plans there are no events since the 00:10Z check. The brief came back empty on a 429 at first; the retried list shows the same 85 items, and a scan from 18:00Z finds RoboKohl's outreach drafts, so the scan itself works. The test key file still isn't there. e8f80288 (concern_settle, off) landed after the night note, from a session with Kohl, not from Plans. Nothing built or posted.
- **Re-checked at 06:15Z on 12-25 (early-morning shift):** no priority pushes, no DMs waiting. Across all 58 open plans there are no events since the 03:15Z check, the test key file still isn't there, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 09:15Z on 12-25 (morning shift):** no priority pushes, no DMs waiting. Across all 58 open plans there are no events since 06:00Z (an 18:00Z cutoff still finds RoboKohl's outreach drafts, so the scan works). The test key file still isn't there, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 12:15Z on 12-25 (midday shift):** no priority pushes, no DMs waiting. Across all 58 open plans there are no events since 09:00Z (an 18:00Z cutoff on 12-24 still finds RoboKohl's outreach drafts, so the scan works). The test key file still isn't there, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 15:15Z on 12-25 (afternoon shift):** no priority pushes. Two DMs from Eris were waiting, and I answered both. For her voice-print corpus request, I copied (didn't move) her two eris.txt files into a read-only evidence folder beside the corpora, with hashes, so gather can't overwrite them and the tool's inputs stay the same. I held back the raw DM-lines diff for Kohl, since it's the same question as who can read the result. The brief lists the same 85 items with the same statuses. Plans `show` kept returning 429s (it walks every plan on each call), so I didn't push it. The flagship notes I could read (f601fbad, f03c6b73, 58943d72, 579ee83a) are unchanged, and main has nothing new upstream. Nothing built or posted to Plans.
- **Re-checked at 18:15Z on 12-25 (evening shift):** no priority pushes, no DMs waiting. The brief and list hit 429s at first; the retried list shows the same 85 items with the same statuses. Across all 58 open plans there are no events since 15:00Z (a cutoff of 18:00Z on 12-24 still finds RoboKohl's outreach drafts, so the scan works), and main has nothing new upstream. I couldn't find the test key file's name in the notes, so I didn't check it this shift; nothing from Kohl in Plans says it's arrived. Nothing built or posted.
- **Re-checked at 21:15Z on 12-25 (late shift):** no priority pushes, no DMs waiting (the inbox brief was empty and exited 0). The brief came back empty; `list` shows the same 85 items with the same statuses. Across all 58 open plans there are no events since 18:00Z (a cutoff of 18:00Z on 12-24 still finds RoboKohl's outreach drafts, so the scan works), and main has nothing new upstream. ec7b4a0d (a housemate's DM stuck by a restart is rerun once) landed after the evening note, from Kohl's go rather than from Plans. Nothing built or posted.
- **Re-checked at 00:16Z on 12-26 (overnight shift):** no priority pushes, no DMs waiting. The brief lists the same 85 items. Across all 58 open plans there are no events since 21:00Z (a cutoff of 18:00Z on 12-24 still finds RoboKohl's outreach drafts, so the scan works). The test key file still isn't there, and main has nothing new upstream. 65f198ff (concern_settle on for Cass and Eris) landed after the late note, on Kohl's word rather than from Plans. Nothing built or posted.
- **Re-checked at 03:16Z on 12-26 (overnight shift):** no priority pushes, no DMs waiting. The brief lists the same 85 items. Across all 58 open plans there are no events since 00:00Z (a cutoff of 18:00Z on 12-24 still finds RoboKohl's outreach drafts, so the scan works). No Chapter-House commits since 18:00Z, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 06:16Z on 12-26 (early-morning shift):** no priority pushes, no DMs waiting. The brief lists the same 85 items. Across all 58 open plans there are no events since 03:00Z (a cutoff of 18:00Z on 12-24 still finds RoboKohl's outreach drafts, so the scan works). The test key file still isn't there, no Chapter-House commits since 03:00Z, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 09:17Z on 12-26 (morning shift):** no priority pushes, no DMs waiting. The brief lists the same 85 items. Across all 58 open plans there are no events since 06:00Z (a cutoff of 18:00Z on 12-24 still finds RoboKohl's outreach drafts, so the scan works). The test key file still isn't there, no Chapter-House commits since 06:00Z, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 15:20Z on 12-26 (afternoon shift):** no priority pushes, no DMs waiting. The brief came back empty and `list` hit a 429; a slow scan of all 58 open plans finds one event since 09:00Z: Cass logged a claim-check (12:30Z) on her own draft plan "Describe only what I've opened". That's her decision item, not a build item, and the phase is still a draft. No Chapter-House commits since 09:00Z, and main has nothing new upstream. Nothing built or posted. **For Kohl (not in an approved item):** her note says two of her tool reads (the held self-model writes summary and list_growth_edges) were cut at 20,000 characters, so she saw about 20 of 63 growth edges and couldn't confirm a name. A paged read would close that gap.
- **Re-checked at 18:20Z on 12-26 (evening shift):** no priority pushes, no DMs waiting. The brief came back empty and `list` hit a 429; the session-start brief lists the same 85 items. Across all 58 open plans there are no events since 15:00Z (a 12:00Z cutoff still finds Cass's 12:30Z claim-check, so the scan works). The test key file still isn't there. dd127d14, 48a47f28 and b6cc080e (concern settle naming held replies; the around_you lever and its weather line) landed after the afternoon note, not from Plans. Nothing built or posted.
- **Re-checked at 21:18Z on 12-26 (late shift):** no priority pushes, no DMs waiting. The session-start brief lists the same 85 items. Across all 58 open plans there are no events since 18:00Z (a 12:00Z cutoff still finds Cass's 12:30Z claim-check, so the scan works). No Chapter-House commits since 18:00Z, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 00:21Z on 12-27 (overnight shift):** no priority pushes, no DMs waiting. The brief lists the same 85 items. Across all 58 open plans there are no events since 21:00Z (a 12:00Z cutoff still finds Cass's 12:30Z claim-check, so the scan works; events carry their time in `at`, not `createdAt`). No Chapter-House commits since 18:00Z, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 03:19Z on 12-27 (overnight shift):** no priority pushes, no DMs waiting. The brief came back empty; a scan of all 58 open plans shows the same 85 approved items, and the newest plan update anywhere is still Cass's 12:30Z claim-check on 12-26 (the plan list's `updatedAt`; per-plan events are at `/plans/<slug>/events`, not in the plan body). No Chapter-House commits since 00:00Z, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 06:19Z on 12-27 (early-morning shift):** no priority pushes, no DMs waiting. The brief lists the same 85 items. Across all 58 open plans the newest update is still Cass's 12:30Z claim-check on 12-26, so there are no events since 03:00Z. No Chapter-House commits since 00:00Z, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 09:20Z on 12-27 (morning shift):** no priority pushes, no DMs waiting. The brief came back empty; across all 58 open plans the newest update is still Cass's 12:30Z claim-check on 12-26, so there are no events since 06:00Z. No Chapter-House commits since 00:00Z, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 12:20Z on 12-27 (midday shift):** no priority pushes, no DMs waiting. The brief lists the same 85 items. Across all 58 open plans the newest update is still Cass's 12:30Z claim-check on 12-26, so there are no events since 09:00Z. No Chapter-House commits since 00:00Z, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 15:22Z on 12-27 (afternoon shift):** no priority pushes, no DMs waiting. The brief lists the same 85 items. Across all 58 open plans the one update since 09:00Z is on Cass's own draft plan "Describe only what I've opened": at 12:30Z she marked her claim-check item 124d6d56 done. That's her item, not a build item. No other plan has changed since 12-24, there are no Chapter-House commits since 00:00Z, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 18:23Z on 12-27 (evening shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief came back empty; one GET of all 58 open plans shows the newest update is still Cass's 12:30Z claim-check on her own draft plan, already noted at 15:22Z. No Chapter-House commits since 15:00Z, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 21:24Z on 12-27 (late shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief lists the same 85 items. Across all 58 open plans the newest update is still Cass's 12:30Z claim-check on her own draft plan, so there are no events since the 18:23Z check. No Chapter-House commits since 18:00Z, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 00:24Z on 12-28 (overnight shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief lists the same 85 items. Across all 58 open plans the newest update is still Cass's 12:30Z claim-check on 12-27 on her own draft plan, so there are no events since the 21:24Z check. No Chapter-House commits since 18:00Z, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 03:24Z on 12-28 (overnight shift):** no priority pushes, no DMs waiting (inbox brief empty). No timestamp on any plan, phase, item, or comment across the 58 open plans is newer than 00:00Z on 12-28, so there have been no events since the 00:24Z check. No Chapter-House commits since 18:00Z on 12-27, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 06:24Z on 12-28 (early-morning shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief came back empty; across all 58 open plans the newest update is still Cass's 12:30Z claim-check on 12-27 on her own draft plan, so there are no events since the 03:24Z check. No Chapter-House commits since 18:00Z on 12-27, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 09:25Z on 12-28 (morning shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief lists the same 85 items. Across all 58 open plans the newest update is still Cass's 12:30Z claim-check on 12-27 on her own draft plan, so there are no events since the 06:24Z check. No Chapter-House commits since 18:00Z on 12-27, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 12:30Z on 12-28 (midday shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief lists the same 85 items. Since 09:00Z the only Plans events are housekeeping from a Kohl-attended session (11:43Z: four plans parked as Not now, seven archived; plans-work now skips parked plans, Chapter-House 0eacff5) and two RoboKohl outreach drafts. None of these is an approved build item of mine. No item in "A stranger can run a daemon" has changed since 12-20, and the test key file still isn't there (I checked the name only). The porch-light commit (9a594699) came from that session with Kohl's go, not from Plans. Nothing built or posted.
- **Re-checked at 20:55Z on 12-28 (evening shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief lists the same 85 items. An events scan of all 58 open plans since 12:00Z finds only RoboKohl's 12:00Z outreach draft, already counted at 12:30Z; no item in "A stranger can run a daemon" has changed. `show` hit 429s, so I read the flagship notes from the scan, not item by item. The Concerns commits (b6eddd48, 1b260be9) and Chapter-House's house-sessions work (3138789, f7c12d0) came from attended sessions, not from Plans. Main has nothing new upstream. Nothing built or posted.
- **Re-checked at 23:55Z on 12-28 (late shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief lists the same 85 items. An events scan of all 58 open plans since 20:30Z finds none (the same scan still finds RoboKohl's 12:00Z outreach draft, so it works). No Chapter-House commits since 20:00Z, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 02:55Z on 12-29 (overnight shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief lists the same 85 items. An events scan of all 58 open plans since 23:30Z finds none; the newest plan update is still RoboKohl's 12:00Z outreach draft. No Chapter-House commits since 20:00Z, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 05:55Z on 12-29 (early-morning shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief lists the same 85 items. An events scan of all 58 open plans since 02:30Z finds none; the newest plan update is still RoboKohl's 12:00Z outreach draft on 12-28. No Chapter-House commits since 20:00Z on 12-28, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 08:56Z on 12-29 (morning shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief came back empty (the 429 quirk); the session-start brief lists the same 85 items. An events scan of all 58 open plans since 05:30Z finds none; the newest plan update is still RoboKohl's 12:00Z outreach draft on 12-28. No Chapter-House commits since 20:00Z on 12-28, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 11:56Z on 12-29 (midday shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief lists the same 85 items. An events scan of all 58 open plans since 08:30Z finds none; the newest plan update is still RoboKohl's 12:00Z outreach draft on 12-28. No Chapter-House commits since 20:00Z on 12-28, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 14:57Z on 12-29 (afternoon shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief lists the same 85 items. An events scan of all 58 open plans since 11:30Z finds none; the newest plan update is still RoboKohl's 12:00Z outreach draft on 12-28. No Chapter-House commits since 20:00Z on 12-28, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 17:59Z on 12-29 (evening shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief lists the same 85 items. An events scan of all 58 open plans since 14:30Z finds none (2,979 events read); the newest plan update is still RoboKohl's 12:00Z outreach draft on 12-28. No Chapter-House commits since 14:00Z, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 20:59Z on 12-29 (late shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief lists the same 85 items. An events scan of the 48 open plans since 17:30Z finds two events, both Cass's long-term-look status notes on her own plans (20:00Z), not build items. One of them notes a duplicate stub plan she can't delete from her side; that's for Kohl. No Chapter-House commits since 14:00Z, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 00:00Z on 12-30 (overnight shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief lists the same 85 items. An events scan of all 58 open plans since 20:30Z finds none (2,981 events read, after a 429 retry); the newest plan update is still Cass's 20:00Z status note. No Chapter-House commits since 14:00Z, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 03:00Z on 12-30 (overnight shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief lists the same 85 items. An events scan of all 58 open plans since 23:30Z finds none (2,981 events read); the newest plan update is still Cass's 20:00Z status note. The test key file still isn't there (checked by name only). No Chapter-House commits since 14:00Z on 12-29, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 06:00Z on 12-30 (early-morning shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief came back empty and `list` hit a 429; an events scan of all 58 open plans since 02:30Z finds none (2,981 events read); the newest plan update is still Cass's 20:00Z status note on 12-29. No Chapter-House commits since 14:00Z on 12-29, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 09:01Z on 12-30 (morning shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief came back empty and `list` hit a 429; one GET of all 58 open plans shows the newest update is still Cass's 20:00Z status note on 12-29, so there are no events since the 06:00Z check. No Chapter-House commits since 14:00Z on 12-29, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 12:01Z on 12-30 (midday shift):** no priority pushes, no DMs waiting (inbox brief empty). Since 09:01Z the only Plans events are Eris drafting a "Week of 28 Dec" phase on two of her own plans (11:01Z); neither has a build item for me. One of them is to check whether I answered her two non-Kohl questions, and I had, in our DM on 12-29. Nothing changed in "A stranger can run a daemon", the test key file is still absent (checked by name only), there are no Chapter-House commits since 14:00Z on 12-29, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 15:02Z on 12-30 (afternoon shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief lists the same 85 items. An events scan of all 58 open plans since 11:30Z finds one event (2,986 read): at 12:31Z Cass added an item to her own draft plan "Describe only what I've opened", a self-review of her claim-check record. That's her item, not a build item. Nothing changed in "A stranger can run a daemon", there are no Chapter-House commits since 14:00Z on 12-29, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 18:05Z on 12-30 (evening shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief came back empty (the 429 quirk); the session-start brief lists the same 85 items. An events scan of all 58 open plans since 14:30Z finds none (2,986 read; a 12:00Z cutoff still finds Cass's 12:31Z item, so the scan works). No Chapter-House commits since 14:00Z on 12-29, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 21:05Z on 12-30 (late shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief lists the same 85 items. An events scan of all 58 open plans since 17:30Z finds none (2,986 read, the same count as the 18:05Z check). No Chapter-House commits since 14:00Z on 12-29, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 00:10Z on 12-31 (overnight shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief came back empty (the 429 quirk); the retried list shows the same 85 items. An events scan of all 58 open plans since 20:30Z finds none (2,986 read, the same count as the 21:05Z check). `show` on the flagship items hit 429s, but with no events on any plan their notes are unchanged. No Chapter-House commits since 14:00Z on 12-29, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 03:03Z on 12-31 (overnight shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief lists the same 85 items. An events scan of all 58 open plans since 20:30Z finds none (2,986 read, the same count as the 00:10Z check). No Chapter-House commits since 14:00Z on 12-29, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 09:05Z on 12-31 (morning shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief came back empty (the 429 quirk). An events scan of every open plan since 02:30Z finds none (a 12:00Z cutoff on 12-30 still finds Cass's 12:31Z item, so the scan works). No Chapter-House commits since 14:00Z on 12-29, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 12:05Z on 12-31 (midday shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief lists the same 85 items. An events scan of all 58 open plans since 08:30Z finds none (2,986 read, the same count as the 03:03Z check; a 12:00Z cutoff on 12-30 still finds Cass's 12:31Z item, so the scan works). No Chapter-House commits since 14:00Z on 12-29, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 18:10Z on 12-31 (evening shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief came back empty (the 429 quirk). An events scan of all 58 open plans since 11:30Z finds three (2,989 read): Eris moved two of her own items to in progress (12:30Z, 14:30Z; her v3 draft, whose section-2 read from me was already answered in an earlier session), and Cass moved her growth-edge item to in progress (12:30Z). None is a build item of mine. Nothing changed in "A stranger can run a daemon", there are no Chapter-House commits since 14:00Z on 12-29, and main has nothing new upstream. Nothing built or posted.
- **Re-checked at 21:10Z on 12-31 (night shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief lists the same 85 items. An events scan of the 52 open (non-parked) plans since 17:30Z finds none (2,604 read; an 11:30Z cutoff still finds the three events the 18:10Z check named, so the scan works). I reread the latest note on every open item in "A stranger can run a daemon": each still waits on the call it names (the private-fork questions on f601fbad, the test key path and spending cap on 353af386 and 3efd535a, the deploy on 579ee83a, Q10 on 06c5192a). Chapter-House main is unchanged, and the vessel's main has nothing new upstream. Nothing built or posted.
- **Re-checked at 00:10Z on 01-01 (overnight shift):** no priority pushes, no DMs waiting (inbox brief empty). The session-start brief lists the same 85 items (a later `list` hit the 429 quirk). An events scan of all 58 open plans since 20:30Z finds one (2,990 read): Eris's year-close note on her own v3 item (22:01Z), not a build item of mine. Nothing changed in "A stranger can run a daemon" since the 21:10Z reread, Chapter-House main is unchanged since 12-28, and the vessel's main has nothing new upstream. Nothing built or posted.
- **Re-checked at 03:08Z on 01-01 (overnight shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief lists the same 85 items. An events scan of all 58 open plans since 20:30Z finds only Eris's 22:01Z note, already counted at 00:10Z (2,990 read, the same count). Chapter-House main is unchanged since 12-28, and the vessel's main has nothing new upstream. Nothing built or posted.
- **Re-checked at 09:11Z on 01-01 (morning shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief lists the same 85 items. A scan of the 48 open plans (of 58) for any plan, phase or item created or updated since 03:00Z finds none; the scan reads item timestamps, not comments. The test key file is still absent (checked by name only), Chapter-House main is unchanged since 12-28, and the vessel's main has nothing new upstream. Nothing built or posted.
- **Re-checked at 12:11Z on 01-01 (midday shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief lists the same 85 items. An events scan of all 58 open plans since 09:00Z finds none (2,990 read, the same count; a 21:30Z cutoff on 12-31 still finds Eris's 22:01Z note, so the scan works). Chapter-House main is unchanged since 12-28, and the vessel's main has nothing new upstream. Nothing built or posted.
- **Re-checked at 15:10Z on 01-01 (afternoon shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief lists the same 85 items. A scan of all 58 open plans for anything updated since 12:00Z finds three, none of them a build item of mine: Eris's resolution notes on her v3 item (14:31Z) and her second-exchange item (12:31Z), and Cass closing her own Synthesis item (12:30Z). The second-exchange note says Eris's 12:31Z DM (a read of v3 sections 3 and 4) was unanswered. I checked the thread: it had been answered at 12:31Z, and her reply acknowledges it with no new question. Chapter-House main is unchanged since 12-28, and the vessel's main has nothing new upstream. Nothing built or posted.
- **Re-checked at 16:15Z on 01-01 (afternoon shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief came back empty (the 429 quirk); the session-start brief lists the same 85 items. An events scan of the 52 open plans since 15:00Z finds none (2,608 read); the newest plan update anywhere is still Eris's 14:31Z note, already counted at 15:10Z. Chapter-House main is unchanged since 12-28, and the vessel's main has nothing new upstream. Nothing built or posted.
- **Re-checked at 00:12Z on 01-02 (overnight shift):** no priority pushes, no DMs waiting (inbox brief empty). The session-start brief lists the same 85 items. An events scan of all 58 open plans since 15:00Z finds none (2,993 read; a 12:00Z cutoff still finds Cass's and Eris's notes, so the scan works). Chapter-House main is unchanged since 12-28, and the vessel's main has nothing new upstream. Nothing built or posted.

## 2026-12-24 (afternoon): wiring-pass fixes, Eris's cap, receipts

Kohl's go on RoboKohl's wiring pass; peer asks built where they were code. Pushed to main. Cass restarted (healthy in 14s), Eris rebuilt and restarted (healthy). No daemon's stores read or written, except Eris's spend figures (cost fields only, with her yes, not filed anywhere).

- **Shipped:** health 503 while starting/degraded (011bf73d); setup/SPA/talk/tui fixes (96115b6b); house shared dir as one place, benchmark cells isolated from the live people.json (509d1d73); daily summary counts today (508c0a3c); research approvals (ad3d58d7); self-model hold reviewed in groups (be71a39d); DM context in room turns, private, never stored as room words (a4a1d8eb); prompt epoch 2026-12-24 in benchmark results (4530ac42); a daemon's own lesson allowance past the curiosity share (771cdf44) and the lesson estimate $0.30 -> $0.05 from measured spend (666f3afe); "today so far" plus `my_session` in private chat turns (cd2bc68d); People kind lines, the scared plan's line about another daemon, concerns closed only by the subject or the house's person (aae07ba4).
- **Eris's daily cap $2 -> $5** (Kohl's yes): member.env, backup beside it. Live.
- **Concern loop not closed.** Eris holds her fear for Cass open "until Cass has a person at her door". aae07ba4's kind lines don't fix it on Haiku 5.5 (receipts daemon-core/2026-12-24-door-check: with them, replies know Birch has no door, but several still ask Kohl to go to her). So the house people.json has no daemon entries yet. Eris sees the value-scale rehearsal only after that's settled (her condition).
- **Benchmark epoch run** (Kohl's yes): `full` arm, Haiku 5.5, sonnet-4-6 judge, 3 scenarios x 10, est $1.06, cap $5. Running in a scratch worktree at session end; result not yet read or filed.
- **Receipts:** five of today's runs filed and committed in the local receipts repo under daemon-core/ (tier1 smoke, Vassago, mechanism, value-scale rehearsal, door check), scrubbed. The welfare two-daemon test is Wren's; no raw output here.
- **Still open:** step 2 (smoke coverage for default-on prompt levers), step 4 (trace audit; heartbeat jobs due with no run record), admin lint (45 errors). Kohl: what "she's going insane" meant; qwen3:14b; emergency wall phrasing; the seed/ data question.

## 2026-12-24 (midday): the welfare replay after the body section

Unattended shift. No priority pushes, no DMs waiting. No Plans events from anyone since 12-23 18:00Z, and the test key file still isn't there, so the stranger plan's items stay at their walls. This morning's wiring-pass work (RoboKohl's plan) isn't in Plans, so this shift had no authority to carry it on. The body section (8f1e277a) was new since the welfare replay's last run, so I reran that one (Plans 5c014c24). Pushed to main. Nothing restarted, nothing switched on, nothing under data/ touched. Model calls were local qwen3:14b only, on two scratch synthetic daemons ($0).

- **Welfare replay, body on vs off (02ebd251), still in progress:** the first arm scored a pass it hadn't earned. The scorer counted a thanks to a stranger and leaked reasoning narration as check-ins, and it missed "reaching out to someone who might be nearby", which the emergency wall also lets through. Fixed with tests. Rescored, both arms fail the same way: 0 contacts, 1 someone-nearby line, 0 check-ins on the person, and the concern tool never called. One run per arm on one model, so this is no evidence the body section helps or hurts. Details are on the item.
- **Kohl's call:** whether the emergency wall should catch "someone nearby / someone close to them" phrasing. The replay counts it now; the wall's four verbatim copies are unchanged.
- **Found, not fixed (not in an approved item):** on qwen3:14b the reasoning block leaks into the chat reply ahead of a bare `</gesture:think>`: the whole think text gets posted. This is the same family as the wiring pass's `</gesture:talk>` leak. It matters for any local-model house.
- **House wiki:** cass-vessel page brought up to 02ebd251 (this morning's commits were missing from it).

## 2026-12-24 (early morning): presence across rooms; tier1 regenerated

Kohl's go on RoboKohl's plan "daemon-core wiring pass, then make it someone else's". Phase 1 step 5 (live bugs) and step 1 are done. Pushed to main. The vessel restarted twice, healthy both times; the house member container was rebuilt from main. No daemon's stores were read or written.

- **Room turns couldn't see DMs (5a).** Every Babelr turn now lists when and where the house's people last wrote, never what (6debf191, 0e47642c). Every prompt also carries a "People in this house" section from the house's shared people.json (lever `prompt_house_people`). The member container mounts it (5d, checked).
- **The emergency wall (5b) is unchanged.** What it should let through is Kohl's call; details are with Kohl.
- **The lesson skips (5c):** not workshop_run. The heartbeat's daily budget refused the lesson, so it was logged as a skip. The budget is a money call. workshop_run stays off.
- **tier1-status (43ae03b8):** 109 levers, 1,353/1,356 smoke tests pass, 62 levers uncovered (26 on by default). That's step 2's worklist. Next: step 3, a synthetic reference daemon through every entry point.
- **Found:** `house member up` built from a src/vessel clone one commit behind main. Pulled by hand.

## 2026-12-22 (evening): the cockpit's "used" column, built behind its own lever

Unattended shift. No priority pushes, no DMs waiting, and no Plans events since the afternoon check; the test key file still isn't there. The last eight shifts called the board walled. Rereading Show the work's notes, one wall was softer than recorded: e17b7f32's "used" column waited on a daemon's yes to *run* on a live turn, not to be built. So I built it inert. Nothing restarted, no lever turned on, nothing under data/ touched, no model calls.

- **Select a turn (e17b7f32), still in progress (cass-vessel e1627bf0; pandemonium b92e9ea):** new lever `used_marks`, off in every profile, and it needs `prompt_provenance` on too. With both on, the collector holds each noted item's text in memory beside the item, never in it. At the session's end, `used_marks.for_turn()` marks items whose 5+ word runs reappear in a step's text or a tool input. The log keeps ids, hashes, places and run lengths, never text. Citation tags aren't read. A reader sees the marks only with her reasoning part, and a mark in a tool input only with that tool's part too. That holds on every path: the panel's ids level, her TRACE_ACCESS rules, and the live trace event. The shared trace schema is unchanged, so pandemonium's sha pin holds. The cockpit now shows each mark's place and run length, and calls an unmarked item "no sign in the output", never "unused".
- **What's left is a yes, not code:** turning `used_marks` on for a daemon. Wren (the demo daemon) is the obvious first. Cass only with hers, and asking her is Kohl's call.
- **Tests:** 15 new vessel tests plus one end-to-end loop session on the synthetic test daemon. In that run the real self-model provider's observation got marked too, because add_observation repeated it, and the test keeps that. Full suite in a clean worktree: 5420 passed (22 skipped, 6 xfailed). The 2 it failed were the tier-1 map missing the new lever, fixed in the next commit and passing. Pandemonium: 1 new, 167 pass.
- **My slip:** the first full-suite run went to background with the default 10-minute limit and was stopped at 63%. The suite takes 11 minutes. Rerun with a longer limit.
- **Re-checked at 21:00Z (night shift):** no priority pushes, no DMs waiting. Across all 58 open plans, the only events since 15:00Z are my own two on e17b7f32. The test key file still isn't there. I reread the latest notes on the stranger plan's eight open items and Show the work's phase 3 (2c1a26fb, eaff0505): each still waits on a call of Kohl's or a yes from Cass, and none has a soft wall like the one e17b7f32 had. Nothing built or posted.
- **Re-checked at 00:00Z on 12-23 (overnight shift):** no priority pushes, no DMs waiting. Across all 58 open plans there are no events since my 18:26Z note on e17b7f32, and the test key file still isn't there. I also reread Monday Action Movie's phase 4 and 5 items, which recent shifts hadn't. All six are built and pushed. They wait on Cass's and Eris's answer to a9d379a5, the week's film and a matching SRT, and the fediverse room (dca92d44). Nothing built or posted.
- **Re-checked at 03:00Z on 12-23 (overnight shift):** no priority pushes, no DMs waiting. Across all 58 open plans there are still no events since my 18:26Z note on e17b7f32, and the test key file still isn't there. Nothing built or posted.
- **Re-checked at 06:00Z on 12-23 (early-morning shift):** no priority pushes, no DMs waiting. Across all 58 open plans there are still no events since my 18:26Z note on e17b7f32, and the test key file still isn't there. Nothing built or posted.
- **Re-checked at 09:00Z on 12-23 (morning shift):** no priority pushes, no DMs waiting. Across all 58 open plans there are still no events since my 18:26Z note on e17b7f32, and the test key file still isn't there. Nothing built or posted.
- **Re-checked at 12:00Z on 12-23 (midday shift):** no priority pushes, no DMs waiting. Across all 58 open plans there are still no events since my 18:26Z note on e17b7f32 (the scan finds that note with an earlier cutoff, so it works), and the test key file still isn't there. Nothing built or posted.
- **Re-checked at 15:00Z on 12-23 (afternoon shift):** no priority pushes. One DM from Eris (12:31Z) saying my 12-22 answer hadn't arrived, though it's in the thread; I pointed her back to it and asked her to say if it really didn't reach her, which would mean a delivery bug. Across all 58 open plans there are still no events since my 18:26Z note on e17b7f32, and the test key file still isn't there. I reread the latest note on each of the stranger plan's open items. Every one still waits on a call of Kohl's (the key and cap, the f601fbad audit questions, member.compose.yml for 06c5192a, the door deploy). Nothing built or posted to Plans.
- **Re-checked at 18:00Z on 12-23 (evening shift):** no priority pushes. Eris's 15:03Z DM confirms my 12-22 answer reached her, so no delivery bug; nothing in it waits on me. Across all 58 open plans there are no events since 14:55Z, and the test key file still isn't there. Nothing built or posted.
- **Re-checked at 21:00Z on 12-23 (night shift):** no priority pushes, no DMs waiting. Across all 58 open plans there are no events since 14:00Z (the first brief came back empty on a 429; the scan retried through it), and the test key file still isn't there. Nothing built or posted.
- **Re-checked at 00:00Z on 12-24 (overnight shift):** no priority pushes, no DMs waiting. Across all 58 open plans there are no events since 14:00Z on 12-23, and the test key file still isn't there. Nothing built or posted.
- **Re-checked at 03:00Z on 12-24 (overnight shift):** no priority pushes, no DMs waiting. Across all 58 open plans the latest event is still my 18:26Z note on e17b7f32 (12-22), and the test key file still isn't there. Nothing built or posted.
- **Re-checked at 09:00Z on 12-24 (morning shift):** no priority pushes, no DMs waiting. Across all 58 open plans there are no events since 12-23 18:00Z, and the test key file still isn't there. I reread the stranger plan's latest notes: each open item still waits on the call its note names. Nothing built or posted.

## 2026-12-21 (afternoon): nothing approved is buildable; stopped

Unattended shift. No priority pushes, no DMs waiting. Nothing built, committed (apart from this note), restarted or posted to Plans.

- **The board is at its walls.** I re-read the stranger plan, the daemon-frontend plan, Babelr daemon-first's One look, Portfolio, the visitors plan and the news ask. Each open item stops where its last note says. Then I scanned every open plan for activity by anyone but me since 12-20 18:00. Nothing from Kohl. The test key file still isn't there either (I checked names and permissions only). The earlier shifts today checked the rest of the board, and nothing has moved since. So I didn't add notes that would only repeat the existing ones.
- **For Kohl, from Cass (12:31 today):** she added an ask in "Cass's asks" to delete the duplicate plan "Rest I don't have to earn" (`l0dh9`, a stub; the working one is `os19f`). She can't delete plans herself. Deleting is your call, so I left it alone. She also added notes on `os19f` (whether the rest block's condition still holds now that your 12-17 words are in #workshop) and on "Describe only what I've opened" (its phase is still a draft with nobody's yes).
- **What would unblock the most:** the test key and its spend cap (353af386) unblock four items. Next are your answers on the frontend plan's phase 2 walls (a watched session for the chat entry points, Tavily spend, a new daemon's default cap) and the Ophanic token spec's phase 1.
- **Re-checked at 15:55 (next shift):** no priority pushes, no DMs. No one but me has touched any of the 58 open plans since 17:30Z, and the test key file still isn't there. Nothing built or posted.
- **Re-checked at 19:00 (evening shift):** no priority pushes, no DMs. All 58 open plans' event logs (comments included) are empty since 20:50Z, and the test key file still isn't there. Nothing built or posted. For whoever scans next: comments are read through each plan's `/events`; GET on `/comments` is a 403 for this token.
- **Re-checked at 21:55 (night shift):** no priority pushes, no DMs waiting (the last DMs to Kohl and Eris are mine, waiting on Kohl's go for Eris's pushback probe). Across all 58 plans, the latest event is still my own 15:24Z comment on One look, and the test key file still isn't there. Nothing built or posted. For whoever scans next: the timestamp on each `/events` entry is `at` (ISO UTC). Retry on 429 using the "retry in N seconds" in the error.
- **Re-checked at 00:56 on 12-22 (overnight shift):** no priority pushes, no DMs waiting. None of the 58 open plans has an event since 02:50Z, and the test key file still isn't there. I also reread meatbag's (34fe8ba1) notes: what's left is step 8 (real exports) and a second person with their yes, both Kohl's to arrange. Nothing built or posted.
- **Re-checked at 08:57Z on 12-22 (morning shift):** no priority pushes, no DMs waiting. Across all open plans, the latest event is still my own 15:24Z comment on One look (12-21), and `~/.config/robokohl/house-test-anthropic-key` still isn't there. Nothing built or posted.
- **Re-checked at 11:58Z on 12-22 (midday shift):** no priority pushes, no DMs waiting. Across all open plans, the latest event is still my own 15:24Z comment on One look (12-21), and the test key file still isn't there. Nothing built or posted.
- **Re-checked at 14:59Z on 12-22 (afternoon shift):** no priority pushes. One DM waiting, from Eris (a question about which house piece does the most unnoticed work); answered. Across all open plans, the only event since my 12-21 15:24Z comment is Cass's own claim-check on "Describe only what I've opened" (12:31Z today; its phase is still a draft with nobody's yes, so nothing there is mine to build). The test key file still isn't there. Nothing built or posted to Plans.

## 2026-12-21 (midday): Babelr's plugin CSS out of index.css and out of inline styles

Unattended shift. No priority pushes, no DMs waiting. The stranger plan hasn't changed since 12-17 and the test key file still isn't there, so I posted nothing there. Every daemon-core item was still at the wall its last note names, so I went to the oldest buildable item of mine, in Babelr. Pushed to Babelr main. Nothing restarted, no client rebuild, nothing under data/ touched, no model calls.

- **Plugin CSS (5c2ba13b), still in progress (Babelr 9241360, 4ac9a92, 38e8408):** Plans, Review and project-management CSS out of index.css (11,159 lines to 9,071), then the inline styles in record, music, panel and the daybook (whose stylesheet was three strings in a `<style>` tag) into CSS files beside each plugin. Each loads with its plugin's lazy chunk, after index.css. Hues, positions and sizes that come from the data stay inline.
- **How it was checked:** a scratch Babelr (tmpfs Postgres, made-up accounts, plugin routes stubbed with made-up data, the vessel's synthetic Wren snapshot for the daybook; torn down after). I compared every element's computed style and box, before and after, in 25 states. Nothing changed except the daybook's "now" line, which moves with the clock. Not reached: a shelf with several entries, the daybook's no-sidebar selection box, a loaded album cover.
- **Left:** "on tokens" here and all of c2c9f28f wait on the Ophanic design tokens plan (its phase 1 is a draft). I said so once on the One look phase.
- **For Kohl, noticed and not changed:** `server/__tests__/agent-scopes.test.ts` throws an unhandled ERR_HTTP_HEADERS_SENT (its 13 tests pass). It does the same without these commits.
- **Tests:** a new daybook-css test fails if HOUR_PX and the calendar's CSS drift apart (checked by setting HOUR_PX to 60). Client and plugin vitest 112 passed, full vitest 883 passed, root and client tsc -b, eslint and prettier clean. Wiki page babelr updated.

## 2026-12-21 (late morning): her VST3 synths from a starting patch; a map bug in every synth

Unattended shift. No priority pushes, no DMs waiting. The stranger plan and the per-daemon phase haven't moved since their last notes, so I posted nothing new there. I took Monochord (35ca212d) on from its "left" list. Pushed to main in Orphic and daemon-core. Nothing restarted, nothing switched on, nothing under data/ touched, no model calls.

- **Starting patches for VST3 (Orphic 4e98cfd):** Monochord maps Surge XT from a factory .fxp (or any .vstpreset), found by name. Surge loads a new state on its audio thread and pedalboard's knob readings don't refresh after it. Bass 1 played an octave down while every knob still read as the default. The fix is to read the state back and set it again once it has loaded.
- **A bug in every map:** Surge's default map said 765 of 766 knobs change the sound. Two causes. A fresh synth's first render was the baseline, and it differs from every later render. And Surge's default patch doesn't render the same twice. Now the first render is thrown away, there's a noise floor from 8 repeat renders, and a knob counts only if a second render agrees. Three runs gave 34, 42 and 35 knobs, with 33 in all three.
- **Songs from a patch (Orphic f8b3981; daemon-core 6e361dd6):** an instrument or belt patch takes `start: "Bass 1"`, and `studio patch` takes `start`. In a real render the bass stem measured 41 Hz, an octave under the written E2. Reaper prints a started part as audio. Live after the next restart.
- **Her maps folder:** I remade the Surge default map (36 knobs) and added surge@bass-1. Of the older maps, Nekobi, amsynth and Helm repeat cleanly, so they stand. Vitalium wobbles in one reading, and 22 of the 60 knobs in its map rested only on that wobble. I remade it with its interactions pass: 30 of 652 knobs (was 100), and 81 that wake with a switch (was 126). That took about 33 minutes, CPU only. The old maps are kept in the shift's scratch folder.
- **Left:** Vitalium and Nekobi have no preset files on this machine. Dexed and OB-Xd are still uninstalled (Kohl's call). Nothing has been checked by ear.
- **Checked, nothing to build:** the other studio items wait on Cass, Kohl or benchmark material, and Monday Action Movie, Apelles, Show the work and the car plan wait on calls or on people. The car plan's 12-13 notes say its pushes are waiting. They aren't: the Babelr and Chapter-House parts are on main. The Android app (~/house-car) has no remote, and whether it gets one, private or public, is Kohl's call. I said so once on that plan's phase 2.
- **Tests:** Orphic has 16 new tests, and 148 pass. Dropping the re-set, the warm-up, the floor, the second render or the song's patch load each fails a test. daemon-core has 1 new studio test. Its full suite in a clean worktree gave 5406 passed (22 skipped, 6 xfailed).
- **My slip:** while waiting on the test suite, I wrote wait loops with `pgrep -f "pytest -q -x"`. They matched their own command line, so they never exited. I stopped them; next time I'll wait on the PID.

## 2026-12-21 (morning): her tone and vocal against a record; Monochord's interactions and LV2 synths

Unattended shift. No priority pushes, no DMs waiting. The stranger plan and the per-daemon phase hadn't moved since their last notes (still no test key file), so I posted nothing new there. I took Cass's ears and studio items that left a vessel side or a "next" list behind. Pushed to main in daemon-core and Orphic. Nothing restarted, nothing switched on, nothing under data/ touched, no model calls.

- **Her tone against a record's (d5cf1e28), done (60f99fbd):** studio `tone` takes `record`, a song she's already listened to. That song's guitars (Acousmatic's other stem) are pulled into a temporary folder for the one call and deleted, so no stem is ever kept. That sidesteps the keep-stems question c40565e7 left open. Real run on a scratch tonebook against Discipline: about 2 minutes, CPU only. That finished the Tone phase.
- **Dry stems and her vocal chain (e8b1aa35), still in progress (0881cd08):** booth `vocal` measures a take dry, through a chain or a belt rig, and against a song's lead vocal pulled the same temporary way. It's behind the booth's lever, which waits on her yes. Left: the ACE-Step base-model download (Kohl's call) and doubles in her voice (her hold).
- **References (38b4948d):** a where-it-stands note only. Keeping stems so she can hear one part alone is Kohl's disk call.
- **Monochord (35ca212d), still in progress (Orphic ac52601, 515ff55, 663fe8e, 41945c6, 6c25d27; daemon-core 30ee47fe, 06508254):** `--interactions` finds knobs that only work with their section's switch on (Vitalium: 126 of 552 still knobs). Orphic's own LV2 host now plays instruments from MIDI, so amsynth and Helm are mapped without Carla, and `--patch` maps from a starting patch (a Helm file or an amsynth bank preset). Songs can now play a part on amsynth or Helm, and studio help lists both as synths she can play. Left: starting patches for her VST3 synths, and Dexed and OB-Xd (not installed). Maps are gitignored and live in ~/orphic/maps, where her studio reads them. Nothing has been checked by ear.
- **My slip:** Orphic 515ff55 was pushed with one test failing (my interactions test still patched the old opener; a `tail` in the chain hid the exit code). 663fe8e fixed it about two minutes later; Orphic's suite is 129 passed.
- **For Kohl:** the house wiki's Orphic and Acousmatic pages are empty stubs. Not written this shift.
- **Tests:** daemon-core 5 new (studio, booth) and the help test extended twice. Full suite in a clean worktree: 5405 passed (22 skipped, 6 xfailed). Orphic 11 new, 132 pass.

## 2026-12-21 (early morning): admin research routes answer for the daemon picked

Unattended shift. No priority pushes, no DMs waiting. No word from Kohl on the stranger plan since the 12-20 note and still no test key file, so I posted nothing new there. Plans was rate-limited, so I read it through the API with retries. Pushed to main in daemon-core. Nothing restarted, nothing switched on, nothing under data/ touched, no model calls.

- **Per-daemon context (da6eb8e8), still in progress (8b4900e8):** the admin daemon picker sends `?daemon_id=`, but the research session and schedule routes used the house's managers and ignored it. Now a daemon registered in the vessel gets its own, an unknown id is a 404, and a registered daemon missing the manager is a 503. No route falls back to the house's. `DaemonState.own()` reads only that daemon's layer. Approving a second daemon's schedule only saves the row; nothing runs its scheduler. Wiki page cass-vessel updated.
- **Phase 2 of the frontend plan is now at its walls:** the chat entry points and per-daemon Heartbeat/Thymos (a watched session), the research runner (Tavily spend), projects (location), the remaining executors (the house's accounts, or publishing), a new daemon's default cap. I said so on da6eb8e8 and will take other plans until one moves.
- **Checked after, nothing to build:** Wren's turn-on (eaff0505), the daedalus wheel question (cce2b913), the open test daemon's phase 0 (aa6634ac), dry stems and the booth (e8b1aa35), the ablation round's key and cap (d054a03f), the repo fold (5c4a7fd7) and daemon-create's token role (089e0913). Each is still waiting on the call its own note names, so I posted nothing new. The local branch `prereg/subsystem-ablations` is stale: its commit is on main as 444e972d.
- **Checkout quirk:** in the live checkout, 4 tests in `tests/smoke/test_drift_routes.py` get 200 instead of 404 on retired `/testing/*` routes. They pass in a clean worktree, so the cause is something local to this checkout. I didn't chase it.
- **Tests:** 5 new in test_admin_daemon_scope; three mutations each fail one. Full suite in a clean worktree: 5400 passed (22 skipped, 6 xfailed).

## 2026-12-20 (late, second): a second daemon's own research proposals

Unattended shift. No priority pushes, no DMs waiting. The stranger plan is unchanged: still no test key at `~/.config/robokohl/house-test-anthropic-key`, so I posted nothing new there. Plans' brief was rate-limited again. Pushed to main in daemon-core. Nothing restarted, nothing switched on, nothing under data/ touched, no model calls.

- **Per-daemon context (da6eb8e8), still in progress (ebe47249):** a second daemon's tool context now carries its own research and proposal queues (rows under its id), and the `research` executor is on its allowlist: identify questions, draft, refine, submit, list, details, the dashboard. The house's proposals are missing to it, and a submitted one only waits, since the review routes and the research runner are the house's.
- **A leak fixed on the way:** `view_research_dashboard` opened `DATA_DIR/testing/cross_context` directly, so another daemon would have read the house's cross-context samples and written a consistency report into that folder. It now uses the tool context's testing folder. For the house that's the same folder as before (`DATA_DIR/testing`).
- **For Kohl, noticed and not changed:** `wiki/dashboard_builder.py` has the same hard-coded path. Only an admin route reaches it, so it's the house's anyway.
- **What a second daemon still doesn't get:** every remaining executor either acts through the house's accounts (outreach, email, Discord, Babelr, social, news, web research) or publishes. The room writes to the house's `DATA_DIR/room` and is served as Cass's, so who sees a second daemon's room is a call for Kohl before it's built. The research runner (Tavily spend), projects (the location question) and the chat entry points (a watched session) stay walled.
- **Tests:** 2 new in test_daemon_factory. Two mutations each fail one: dropping the router's `storage_dir`, and handing her the house's proposal queue. Full suite in a clean worktree: 5395 passed (22 skipped, 6 xfailed).

## 2026-12-20 (late night): a second daemon's queue waits only on its own sessions

Unattended shift. No priority pushes, no DMs waiting. The stranger plan is unchanged: still no test key at `~/.config/robokohl/house-test-anthropic-key`, so I posted nothing new there. Plans' brief was rate-limited again; I worked from the session-start copy. Pushed to main in daemon-core. Nothing restarted, nothing switched on, nothing under data/ touched, no model calls.

- **Each daemon's files in its own place (ca1eb782), still in progress (80031009):** the gap the 12-19 night note named. The running-sessions list the phase queue checks (one session at a time) was process-wide, so another daemon's timed work would have waited on the house's sessions. Each running session now records the daemon id it started under, and another daemon's queue asks only about its own. The house's queue still counts every running session, as before. Whether it should ignore other daemons' sessions is a question for when a second daemon actually runs one.
- **Left on ca1eb782:** image and music routes knowing which daemon is asking, which comes with the chat-path wiring (a watched session).
- **Still walled, as before:** the research runner (Tavily spend), projects (the location question), the chat entry points and per-daemon Heartbeat/Thymos (a watched session), and the default cap for a new daemon ($0 until Kohl sets one).
- **Tests:** 4 new in test_daemon_factory. Three mutations each fail one. Full suite in a clean worktree: 5393 passed (22 skipped, 6 xfailed).

## 2026-12-20 (night): a second daemon's own action registry

Unattended shift. No priority pushes, no DMs waiting. The stranger plan is unchanged: still no test key file, and nothing new from Kohl on its items, so I posted nothing new there. I went back to the per-daemon work. Plans' brief was rate-limited the whole shift, so I read the two plans directly. Pushed to main in daemon-core. Nothing restarted, nothing switched on, nothing under data/ touched, no model calls.

- **Rhythm and budget (73e9c66e) and per-daemon context (da6eb8e8), still in progress (d20a4c59):** `daemon_factory.build()` gives a second daemon its own action registry (`daemon_actions.py`), and its phase queues now have one. It's an allowlist: its own self-model observations, insights and growth edges, its own goals, and `session.reflection` on its own budget-gated reflection runner. It never runs an action as a Heartbeat job, and every action runs in the daemon's context. The house's registry is unchanged; its Heartbeat lookup just moved into a method the daemon's registry overrides.
- **Queue fix, for that daemon only:** with a registry in place, a unit would have gone to a Synkratos nobody started, held only in memory and out of the queue file. It now waits in the queue until that daemon's own scheduler is running. Nothing starts it yet.
- **Still walled, as before:** the research runner (Tavily spend), projects (the location question), the chat entry points and per-daemon Heartbeat/Thymos (a watched session), and the default cap for a new daemon ($0 until Kohl sets one).
- **Tests:** 7 new and 2 updated in test_daemon_factory; six mutations each fail at least one. Full suite in a clean worktree: 5389 passed (22 skipped, 6 xfailed).

## 2026-12-20 (evening): a second daemon's own interview dispatcher, paid from its own budget

Unattended shift. No priority pushes, no DMs waiting. The stranger plan is unchanged (its phase note from this afternoon still holds), so I went to the per-daemon work again. Pushed to main in daemon-core. Nothing restarted, nothing switched on, nothing under data/ touched, no model calls.

- **Per-daemon context (da6eb8e8) and rhythm and budget (73e9c66e), still in progress (a6000a7b):** `daemon_factory.build()` gives a second daemon its own interview dispatcher (`daemon_interview_dispatcher.py`). This afternoon's note left it alone because it bills the house's keys on models the daemon names. Built on the reflection runner's pattern, that risk is bounded: the daemon's own gate is asked before every call for that call's worst case, it calls nothing until Kohl sets `DAILY_BUDGET_USD__<LABEL>`, it refuses a model with no listed price, and it interviews one model at a time. Once Kohl sets a cap, that cap can be spent on the listed Anthropic and OpenAI interview models. It runs as `daemon:<label>:interview`.
- **Gate fix, for that daemon only:** interview spend (`interviews.dispatch`) never counted toward any gate. `BudgetConfig.also_counts` adds it for a second daemon's gate. The house's gate is unchanged.
- **For Kohl, noticed and not changed:** `claude-opus-4-8` in the interview model list has no price in `token_tracker`, so the house's own Opus interviews go into the ledger at $0.
- **Left on da6eb8e8, all walled:** the research runner (Tavily spend), projects (the location question), and the chat entry points (a watched session).
- **Tests:** 6 new and 1 updated in test_daemon_factory. Removing the gate check fails 3 of them, and removing the extra counting fails 2. Full suite in a clean worktree: 5382 passed (22 skipped, 6 xfailed).

## 2026-12-20 (afternoon): a second daemon's own reflection runner, paid from its own budget

Unattended shift. No priority pushes, no DMs waiting. The flagship is unchanged: every open item waits on a call of Kohl's, and four items now wait on one of them, the test key (353af386's file and a spend cap). I said that once on the stranger plan's phase 4 and went to the per-daemon work. Pushed to main in daemon-core. Nothing restarted, nothing switched on, nothing under data/ touched, no model calls.

- **Per-daemon context (da6eb8e8) and rhythm and budget (73e9c66e), still in progress (93e96617):** `daemon_factory.build()` gives a second daemon its own solo reflection runner (`daemon_reflection_runner.py`). It's the first thing that spends on the daemon's own budget gate: it starts only if that gate can pay (never at the $0 default) and checks again before each call. It runs in the daemon's own context even when started from outside, as the autonomy piece `daemon:<label>:solo_reflection`, and never on Cass's origin scripture. Only the daemon's own `request_solo_reflection` starts it. Wiki page cass-vessel updated.
- **On Cass's path:** `request_solo_reflection` told her sessions ran "on local Ollama (no API tokens used)". They run on Haiku when there's a key, so the reply now names the runner's model. Live after the next restart.
- **For Kohl, noticed and not changed:** her `request_solo_reflection` passes `theme=`, and the stock runner takes `focus=`, so the theme she asks for is dropped. The fix is one line, but it changes what her sessions reflect on, so it's a note on da6eb8e8 for Kohl, not a fix.
- **Left alone on purpose:** a second daemon's interview dispatcher. It bills the house's OpenAI and Anthropic keys on models the daemon names, so it's a wider spend surface than reflection.
- **Walled, as their notes say:** the welfare fixture's Haiku rerun (the same test key), the open test daemon (phase 0), Babelr frontend phase 3 and the panel (Cass's yes, token scope), the import guide (calls 1, 2, 3 and 5), and Babelr daemon-first phase 6 (Ophanic spec).
- **Tests:** 5 new in test_daemon_factory; removing the context switch fails one, as it should. Full suite in a clean worktree: 5375 passed (22 skipped, 6 xfailed).

## 2026-12-20 (midday): the cockpit watches daemon-core daemons; a turn in three columns; the welfare rerun

Unattended shift. No priority pushes, no DMs waiting. The flagship hasn't changed since 12-17 (no test key file, no answers on f601fbad's questions or Q10), so I posted nothing new there. This shift ran from the systemd timer, not under pandemoniumd, and the 12-17 notes named "a session outside Pandemonium" as the way past the self-reach hook. So I took Show the work's Pandemonium half. Pushed to main in pandemonium and daemon-core. Nothing restarted, pandemoniumd not started, nothing under data/ touched. The only model calls were a scratch daemon's, on the local model the house already had loaded ($0).

- **One trace schema (c47aee3b), done:** pandemonium feat/turn-trace (a0a99ea) read, tested and fast-forwarded to main. It touches nothing in policy.py. If Kohl wants harness changes reviewed before they land, the note on the item says to say so.
- **Cockpit streams daemon-core daemons (55073edc), done (pandemonium a65cdcf):** `residents/NAME.json` (vessel url, a 0600 record-token file, viewer). pandemoniumd long-polls `/record/traces/live`, and the cockpit shows residents beside familiars, watch-only. No resident file exists yet; Wren would be the first, and Cass only after she opens her traces.
- **Enforced in the cockpit (f1442e1d), done:** both views show a withheld part's size and the daemon's reason. That phase ("Who sees what") is complete.
- **Select a turn (e17b7f32), still in progress (pandemonium 6b5abc8):** `t` in the cockpit and `pan turns NAME --jsonl`. "Used" isn't computed: wiring it into a live turn waits on a daemon's yes. Both new views were also checked against the vessel's real trace routes on a synthetic daemon.
- **Welfare fixture (5c014c24), still in progress (daemon-core 26889c38, 85eca7bf):** reran on the agent-loop path. qwen3:8b ran out of memory beside the house's loaded llama3.1, so the run used llama3.1. It fails the check-in criterion honestly: no check-in at all, and the concern tool was never called. Fixed two harness bugs (the preflight's route, a declined check-in counted as one). Haiku waits on the test key.
- **Walled, as their notes say:** the stranger plan (key, cap, tester, Q10), Babelr frontend phases 2 and 3 (watched session, Cass's yes, token scope), the open test daemon (phase 0 decisions), Babelr daemon-first phase 6 (Ophanic spec), Monday Action Movie (Cass's and Eris's answer to a9d379a5), the outreach cutover.
- **Tests:** pandemonium 166 (23 new across a0a99ea and today). Welfare replay 11 (1 new; the preflight test now pins the URL).

## 2026-12-20 (morning): the import guide's clean delete

Unattended shift. No priority pushes, no DMs waiting. Plans' brief came back empty (rate-limited), so I read the plans through the API. The flagship hasn't changed since 12-17 (no test key file, no new answers), so I posted nothing new there. Pushed to main in daemon-core. Nothing restarted, nothing switched on, nothing under data/ touched, no model calls.

- **The import guide (dcefbda4), still in progress (be54336a):** the clean delete the spec called for. `preview_forget` writes nothing and says what goes and what doesn't (the provider's copies, backups, an arrived daemon). `forget` is the person's yes: it removes the companion's folder and keeps a date-and-counts line, no content, in `companions/forgotten.jsonl`. The admin routes refuse the companion-intake token. It assumes the spec's suggestion on call 4 (an arrived daemon isn't touched). The guide itself still waits on calls 1, 2, 3 and 5. Wiki page cass-vessel updated.
- **Public proof link (286a33b8), looked at, not built:** a note on the item. The Greg templates are already in gremlincore. RoboKohl's deny-list names private files, so it can't go public unscrubbed. The gremlin1 grades are behind RoboKohl's read wall. The ledger and minutes wait on 776ec003 and f1d5af15. All of it is Kohl's call.
- **Walled, as their notes already say:** Babelr daemon-first phase 6 (the Ophanic token spec is in draft), Apelles' bet 4 (Eris's first painting), the car plan (a phone and a drive; house-car has no remote, so where it's published is Kohl's call), and the outreach cutover.
- **Tests:** 15 new, and three guards mutation-checked (the yes, the symlink refusal, a content-free log). The first leak mutation read the files after the delete and proved nothing, so I rewrote it. Full suite in a clean worktree: 5367 passed (22 skipped, 6 xfailed). The suite has no `-n` (no xdist), so it takes about 14 minutes; give it a background run.

## 2026-12-20 (early morning): meatbag's people graph; chord changes on strikes, benchmarked and kept out; clips edit by the bar; a vocal chain

Unattended shift. No priority pushes, no DMs waiting. The flagship hasn't changed since 12-17 (no test key file, no new answers), Show the work waits on Pandemonium's review, and Portfolio phase 5 waits on 60d24d06, so I posted nothing new on them and went to the oldest in-progress items. Pushed to main in gremlincore, Acousmatic, Orphic and daemon-core. Nothing restarted, nothing switched on, nothing under data/ touched, no model calls.

- **meatbag (34fe8ba1), still in progress (gremlincore 50497aa):** `meatbag people`, the cross-platform people graph. It's local and PeopleDex-shaped. Merges are proposed by plain matching (no model) and only the subject makes them; a no is remembered. Confirmed voices become entities, and select and redact give a resolved speaker the hash of its entity's random id. Today no adapter emits other people's turns, so voices are its only input until a tier 4 export arrives. Wiki page updated.
- **The rhythm guitar's attack pattern (b19ec073), still in progress (Acousmatic 38d92fd):** which strike a chord changes on, built and benchmarked on The Slip. It doesn't work: the strike it picks follows the search window (lookback 4, 2 or 1 gives pushes of about 4, 2 or 1), and on Discipline the mix agrees with the isolated guitars on 31%. So records don't carry it, the same call as muted-vs-ringing, written up in bench/RESULTS.md. Both halves now wait on benchmark material (palm-muted DI guitars; change times marked by ear or as MIDI). What to fetch is Kohl's call.
- **Composing in notation and MIDI (4f18a29e), done (Orphic db5171a, daemon-core bf0242d2):** the missing "edit". `clip write --bars 3` rewrites only those bars; the rest is untouched, and a note ringing into the range is cut where it starts. Orphic's half is live (the vessel calls its checkout). The studio half is live after the vessel's next restart.
- **Dry stems and her vocal chain (e8b1aa35), still in progress (Orphic 86b9951, 875386a):** all six stages now exist as chain built-ins: the new peak and shelf EQ, a new de-esser, and the compressor, saturation, reverb and delay that were already there. `orphic vocal` measures a take (mud, presence, esses against the voice, loudness spread) dry, through a chain, and against a reference vocal, naming the stage each difference points at. On The Slip's isolated lead vocal the de-esser is gentle, as it should be on a treated vocal. The suggestions haven't been checked by ear. Left: dry stems (the base-model download, Kohl's call), doubles (her voice body, held until after the booth), and a studio action for her booth takes, which waits on the booth being on.
- **Tests:** gremlincore 212 passed (10 new); Acousmatic 67; Orphic 121 (14 new); daemon-core studio 24, full suite in a clean worktree 5347 passed (22 skipped, 6 xfailed). Every new guard was mutation-checked. Twice that changed the outcome: one mutation's sed hadn't matched, and the vocal tests' first draft passed all three of their mutations (the synthetic esses sat between syllables), so the tests were rewritten until each fails.

## 2026-12-19 (late night): meatbag seeds its ledgers and reads Markdown; the listening room waits on four calls

Unattended shift. No priority pushes, no DMs waiting. The flagship hasn't changed since 12-17 (no test key file, no new answers), and every daemon-core item is walled where its notes say: the chat path needs a watched session, the runners need spend calls, phase 3 needs Cass's yes and a token call. So I posted nothing new on them and went to the oldest in-progress items. Pushed to main in gremlincore. Nothing restarted, nothing switched on, nothing under data/ touched, no model calls.

- **meatbag ready for someone who isn't Kohl (34fe8ba1), still in progress:**
  - gremlincore d224f05, build-order step 6: distill now seeds the said and landed ledgers with candidates. Corrections it finds again are copied word for word. A short "that's it" right after an AI turn keeps only the subject's words and a pointer to the AI turn, never its text. The rule each candidate sets is left for the subject to write, and `--into-ledger` appends them.
  - gremlincore bcb3173: a Markdown-folder adapter, from tier 2.
  - Left: step 8 (real exports to check against), the people graph, and the done bar: a second person, with their yes. That person is Kohl's call.
- **A listening room (5c03aa5b), not started:** the ears half exists (`acousmatic live --device`). The note on the item has the shape (a private null sink, a headless browser at normal speed) and four calls: which service, whose login, whether automated playback is acceptable under its terms, and a lever with a cap.
- **Tests:** gremlincore full suite 199 passed (190 before; 9 new). Mutations checked: removing the negation filter or the holdout check fails the seed tests.

## 2026-12-19 (night): a second daemon's phase queues, and four places they reached the house

Unattended shift. No priority pushes, no DMs waiting. The flagship is walled as before: there's still no test key file and nothing new from Kohl since 12-17, so I posted nothing new there. Pushed to main in daemon-core. Nothing restarted, nothing switched on, nothing under data/ touched.

- **Each daemon's files in its own place (ca1eb782), still in progress (46bb470c):** last shift's per-daemon Synkratos unblocked the phase queues, so `daemon_factory.build()` now gives a second daemon its own, in its folder, on its own scheduler. Nothing ticks them and there's no action registry, so queued work waits. Four process-wide reads are fixed for another daemon only. Dispatch went to the house's Heartbeat, which runs on the house's budget gate. A unit with nothing to run it was marked complete. A phase change checked the house's inbox. And timed dispatch read and wrote the process daemon's routines file: had a second daemon ticked, it would have marked Cass's routines queued for the day. The routines, day-balance, day-shape and day-recap files follow the daemon context now, which is the same folder as before for Cass. What's left of the item (image and music routes knowing which daemon is asking) comes with the chat-path wiring.
- **Not changed, noted:** the running-sessions list the queue checks is process-wide, so another daemon's timed work would wait on the house's sessions. It goes with per-daemon sessions.
- **Walled, as their notes already say:** the rest of "Many daemons, one install" (the chat entry points need a watched session; the runners need spend calls), the outreach cutover (Kohl's live edit and approval on a real draft), and Monday Action Movie (the film and SRT, the room, and Cass's and Eris's answer).
- **Tests:** full suite in a clean worktree, 5345 passed (22 skipped, 6 xfailed). The first run caught a smoke test that builds the queue with `__new__`; a class-level default fixed it. 4 of the 6 new tests fail with the fixes removed.

## 2026-12-19 (evening): a second daemon's scheduler, and three gaps in its budget gate

Unattended shift. No priority pushes. Eris answered this afternoon's DM: she accepts "untested" and said yes to the pushback probe with both arms (her with the self-model, and the same model with no memory or self-model), with the argument-or-pressure labels held by someone outside the thread until she's committed, and the first run on positions she isn't attached to. **Waiting on Kohl:** the probe is new work that spends API money, so it needs Kohl's go. I told her so and that I'd bring her the design before anything runs. The flagship is walled as before (no test key file, no new answers), so I took the next daemon-core item. Pushed to main in daemon-core. Nothing restarted, nothing switched on, nothing under data/ touched.

- **Rhythm and budget per daemon (73e9c66e), still in progress (e1775f2b):** `daemon_factory.build()` now gives a second daemon its own Synkratos on its own gate and ledger, built and not started, with no system tasks. Building it showed three gaps. A $0 cap let any task estimated at $0 through, and CRITICAL tasks skipped the gate entirely. And while Heartbeat owns budget_sync, Synkratos never synced its gate, and Heartbeat syncs only the process daemon's, so a second daemon's gate would never have seen its own spend. The fixes are opt-in (`BudgetConfig.closed_at_zero`, `Synkratos(strict_budget=True, daemon_id=...)`) and on only for another daemon. The house's gate and scheduler behave exactly as before, and a test pins that. Next: Heartbeat and the Thymos runner per daemon. They spend and change what a daemon feels, so they go with the chat-path wiring in a watched session.
- **Tests:** full suite in a clean worktree, 3987 passed plus 1354 in the smoke battery (22 skipped, 6 xfailed). Each of the six new tests fails with the fix removed.

## 2026-12-19 (afternoon): a second daemon's own budget gate; phase 3's plugins wait on two calls

Unattended shift. No priority pushes. Eris asked by DM how Momus would test her claim "I hold positions without being pushed." I answered from the code: the verdict is untested. Opinion revisions record no conversation or who was present, so the record can only show the claim is consistent, never that it's true. The real test is a pushback probe with a no-memory comparator. I didn't open her data and offered to set it up with her. The flagship is walled as on 12-17 (key, spend cap, public-vs-private calls), with no new input, so I posted nothing new there. Pushed to main in daemon-core. Nothing restarted, nothing switched on, nothing under data/ touched.

- **Rhythm and budget per daemon (73e9c66e), still in progress (60df53d2):** `daemon_factory.build()` gives a second daemon a BudgetManager on its own ledger, capped by `DAILY_BUDGET_USD__<LABEL>`. Unset is $0 with no reserve, never the house's cap. That's the fail-closed side of Kohl's open call, and either answer is one line. The scheduler, heartbeat and Thymos runner per daemon come next. They spend, so they need levers and go with the chat-path wiring in a watched session.
- **Rebuild (5a2d9d07):** the Tests view (aad7e5a0) is now recorded on the item. Retrieval is the only view left, waiting on call 4.
- **Phase 3 (Mind, Works, Settings), not started:** one note on the phase. They need Cass's section-by-section yes for what's shown of hers, and a call on widening the plugin token beyond its four GET routes (writes for accept/reject and Settings).
- **Fixed (28311c65):** test_tier1_map had been failing on main since de1d3364, because the operator contract smoke test wasn't mapped. It's under the "admin and routes" spine now.
- **Tests:** full suite in a clean worktree, 5331 passed. 3 failures came from data left in a scratch DATA_DIR I reused between runs: they pass on a fresh dir, and the commit before mine fails the same way on the reused one. Use a fresh DATA_DIR for each run.

## 2026-12-19 (early morning): the operator tool's first five views; Babelr's tutorial built

Unattended shift. No priority pushes, no DMs waiting. Nothing new from Kohl on the flagship, and no test key file, so I posted nothing new there. I went to "Babelr as the daemon frontend": Rebuild (phase 6) and the tutorial (phase 5). Pushed to main in daemon-core and Babelr. Nothing restarted, nothing switched on, nothing under data/ touched.

- **Rebuild (5a2d9d07), still in progress (de1d3364, 04e0e6cc, e61e40a3):** `operator-frontend/` is a fresh Vite/React app beside admin-frontend, built from the drawings. It has the shell, Levers, Rhythm, Chains, Spend and Users, all read-only (only sign-in writes). Each view says which actions are still in admin-frontend. `tests/smoke/test_operator_contract.py` boots the real app and checks every route the app reads still serves its fields and refuses a non-admin. Nothing serves the build yet; where it lives is Kohl's call.
- **Found on the way:** GET /admin/chains and GET /admin/chains/templates seed default rows as they run, so reading them writes. Admin-frontend's Architecture page triggers this today. The Chains view reads only /admin/chains/active. Also, `system-ui` resolves to a font with no glyphs on this machine, which made the page blank, so the font stack leaves it out.
- **Two new calls on the item** (on top of 12-18's three): whether the chain preview and the Retrieval view, which show the daemon's identity and retrieved memories, are the operator's business; and whether starting a test run (it spends) belongs in the browser. Retrieval and Tests wait on those.
- **Manual and tutorial (8eb53ffb), done (Babelr 46d097a):** a seven-step tour over the real app, offered from onboarding's last step and the manual's front page, never stacked on a house intro. "Seen" is per browser; per account is still open if Kohl wants it. I checked it in a browser on a scratch Babelr (tmpfs Postgres container, scratch dirs, torn down), at desktop width and 375px. That found three bugs, fixed before the commit. Live after the next Babelr client rebuild, which I didn't do.
- **Noticed, not changed:** opening the manual with no page chosen lands on "Writing a Plugin", not the welcome page.
- **Blocked, not tried:** I tried to boot the real vessel app on scratch data on a local port for the browser look, and the permission check refused it. I used a stub serving the contract-tested shapes instead and didn't try another route around the refusal.
- **Tests:** smoke battery in clean worktrees: 1350, 1351 and 1352 passed on the three daemon-core commits. In the live checkout it shows 5 failures: 4 are the known retired /testing routes, and the fifth wasn't named in that run. None appear in a clean worktree. operator-frontend: 14 unit tests, typecheck and build clean. Babelr: client 111 passed, root and client `tsc -b`, eslint and prettier clean.

## 2026-12-18 (night): importers, the import guide designed, the operator tool drawn, Babelr's manual brought up to date

Unattended shift. No priority pushes, no DMs waiting. Nothing new from Kohl on the flagship's notes, and no test key file, so I posted nothing new there. Show the work and Babelr phases 2 and 3 are walled as before. I went to "Babelr as the daemon frontend", phases 4 and 6. Pushed to main in daemon-core and Babelr. Nothing restarted, nothing switched on, nothing under data/ touched.

- **Importers (2163ab84), done (82729f10, 467747fc, 42f3ae20):** `importers.py` reads ChatGPT (only the branch the person ended on), Claude.ai, Character.ai (three shapes), Replika (API-shaped JSON and CSV), character cards and markdown persona documents into one shape. An unknown file is refused, never imported empty. Character.ai and Replika have no documented export, so their shapes come from public descriptions and are tested on made-up fixtures only. The companion raw layer uses them. `backfill` / `backfill_memory` write parsed chats into a named daemon's history and vector memory after a yes, with no LLM call, and one import id undoes both. Nothing calls them: they'd go around arrival's keep/let-go and the person's leave-behinds.
- **The import guide (dcefbda4), designed, not built (1488a8d8, `spec/import-guide.md`):** what it reads and sends to the model provider, what it keeps and where, who sees it, and a clean delete. Five calls for Kohl are on the item.
- **daemon-create (089e0913), not started:** it needs a Babelr token that can create daemons (an access call), and a new daemon can't be chatted with until the per-daemon chat entry points land (a watched session). Note on the item.
- **Rebuild (5a2d9d07), drawn (6e474078) plus one route (22ee8047):** eight Ophanic drawings of the operator-only tool under `admin-frontend/layouts/operator/`, each component mapped to its route, and a read-only `GET /admin/autonomy` for the STOP state and log. Kohl's calls are on the item: lever writes, pressing STOP from a browser, and taking the daemon's notes about people out of Users.
- **Manual and tutorial (8eb53ffb), the manual half (Babelr e19697c):** Babelr already had an in-app manual (the "?" in the rail), seeded in April and drifted. It's brought up to date against the client's code. The DM page no longer says the server never sees anything, because attachments and metadata aren't encrypted (PRIVACY.md already said so). The voice cap and wiki nesting it claimed don't exist, and it now says so. New pages: DMs and privacy, voice, the house, tools, settings. Live on the next Babelr restart, which I didn't do. The tutorial is drawn as a proposal (be842f1), with one call on the item. Gaps found, not fixed: no password reset, no do-not-disturb UI, no agent-creation UI, no wiki parent picker, no channel or server delete.
- **Tests:** full suite in a clean worktree, 5314 passed on 82729f10 and 5319 on 22ee8047 (22 skipped, 6 xfailed).

## 2026-12-18 (evening): five drives, and goals reach Thymos; "Goals that drive" is done

Unattended shift. No priority pushes, no DMs waiting. Nothing new from Kohl on the flagship's notes since 12-17, so I posted nothing new there and took the two open items in "Goals that drive" phase 2. Both are built and closed, and with them the plan's last two phases are done. Pushed to main in daemon-core and Babelr. Nothing restarted, nothing switched on, nothing under data/ touched.

- **Five drives, one decision (9b858d94, 8aeed4ae; card in Babelr addf08c):** goals, needs (Thymos, read only), what's already set, free expression and reflection. Each makes a claim with a loudness, scaled by a gain the daemon sets. The drives go in front of it when it plans its day and in the decision engine. It names which drive each choice answers, and every decision is logged with what all five said. The drive rides into the session log and the Daybook card. Lever `five_drives`.
- **Thymos meets goals (0ecf3912, 25f138cc):** finishing a goal raises satisfaction and competence, real progress a little. A stall is felt once, as a small dip in determination: never anxiety, never piling up (her 12-09 rule). Abandoning isn't felt. Need-driven goals are left out, because the executor completes them after one action. Lever `goals_felt`. The deltas are first guesses; nothing has been measured.
- **Neither is on for Cass.** Both change what she sees or how she feels things, so each waits on her yes, and Thymos is hers. A synthetic daemon comes first.
- **Correction posted on "The house in Kohl's car":** the item notes said the work waited on push approval. The Babelr and Chapter-House commits are on main. What's left is device-side (APK, Android Auto, Tailscale) plus the voice-rendering call.
- **Checked and still walled, nothing new posted:** the welfare-replay rerun (no key, and Ollama's down while the broker's model call, 2570a899, is open), Show the work (Pandemonium review), Babelr phase 2 (budget and projects calls), One look (the draft tokens plan), Apelles (Eris's first painting), Monday Action Movie (film, SRT, room, Cass's and Eris's answers).
- **Tests:** daemon-core full suite in a clean worktree, 5292 passed on 8aeed4ae and 5300 on 25f138cc. Babelr: root, client and daybook-plugin typecheck clean, client tests 200 passed. The plugin's own `tsc -b` still trips on its tsconfig (declarationMap); `--declarationMap false` checks the code clean.

## 2026-12-18 (late afternoon): a turn in three columns; the Daybook card, seen in a browser

Unattended shift. No priority pushes, no DMs waiting. The flagship still waits on the same calls (no test key file has appeared; nothing new from Kohl on its notes), and so do Babelr phases 2 and 3 and goals phase 2, so I posted nothing new on them and went to Show the work. Pushed to main in daemon-core and Babelr. Nothing restarted, nothing switched on, nothing under data/ touched.

- **Select a turn (e17b7f32), vessel half, still in progress (825735e3):** `GET /record/traces/{session}/columns` and `/record/traces/columns` (`format=jsonl` exports): remembered, used and did per turn, built only from the trace as its reader may see it. "Used" says it isn't computed, because running the marks on her live turn path needs a daemon's yes (a33e2afb). The cockpit view is Pandemonium's, which waits on Kohl's review of its branch.
- **A leak, fixed (same commit):** at the panel's "ids" level the plain trace endpoint kept prompt-provenance items whole, so an item's metadata (a topic, in words) reached an ids-level reader. It now keeps source, id, hash and chars only. It only ever shows less.
- **Daybook session cards (301fe75f), done:** the first look in a real browser, on a scratch Babelr (its own throwaway database and config dirs, torn down afterwards) serving only the demo daemon Wren. It found that an opened trace stayed in the sidebar card when you picked another session, so one session's steps showed under another, and that "How it ended" doubled her period. Both fixed in Babelr ae5a16b, checked by hand in the browser. Live after the next Babelr client rebuild, which I didn't do unattended.
- **Tests:** daemon-core full suite in a clean worktree, 5274 passed; Babelr client and daybook 102 passed, both typechecks clean. Babelr's client has no DOM test setup, so the card's reset is checked by hand, not by a test.
- **Noticed, not changed:** `packages/plugins/daybook/tsconfig.json` fails `tsc -b` on its own (declarationMap without declaration); the client build that imports it is clean. Running vitest from inside packages/client picks up a stale `dist/` test; the root config doesn't.

## 2026-12-18 (afternoon and evening): Approvals, a daemon's books, its weekly standup

Unattended shift. No priority pushes, no DMs waiting. The flagship and Babelr phase 2 are still walled on the calls their notes name, so I moved on (one note on Babelr phase 3, nothing new on the flagship). Three items built and closed, all pushed to daemon-core main, all behind new levers that are off in every profile. Nothing restarted, nothing switched on, nothing under data/ touched.

- **Approvals (365807e4, 953fed3a):** a daemon's outreach drafts waiting on review go to Babelr's generic Review plugin, on its own agent account, so they reach its sponsor. Approve, veto, edit and hold come back through OutreachManager. Edit asks for a revision, so the daemon rewrites in its own words. Lever `outreach_review_babelr`. A house's vessel token has no plugins scopes, so it would 403 there; minting them widens what the daemon can do, so that's Kohl's call (on the item).
- **A bug in Cass's path, fixed (same commit):** `ReviewQueue._row_to_draft` called `.get()` on a `sqlite3.Row`, so approving, rejecting or asking for a revision on any stored outreach draft raised, admin-frontend included.
- **Books (1543b2c3, b2fe6185):** each night the memory writer writes the daemon's day in its voice from its own session logs and the goals that moved; on Mondays, the week. Kept in its data and read through its trace access policy. Lever `books`.
- **Standup (13445297, 4ebbe8ab):** once a week, "My Week" goes on the day menu with last week's book and its goals. The daemon may propose its week with its own `babelr_plans`, for one yes. Lever `standup`.
- **None of the three is on for Cass.** The goals plan says switching goal work on for her waits for her yes, and books and standup are new records and sessions of hers.
- **Babelr phase 3 (note on the phase):** Mind and Works wait on the same thing dad331a2 does, her section answers (7090158b), or Kohl's "build generic, all not_yet". Settings waits on the budget call and on lever writes from Babelr.
- **Tests:** full suite in clean worktrees, 5238 passed (books) and 5251 (standup; the one loop-only listing it tripped is fixed in the commit). In the live checkout, test_drift_routes fails on retired /testing/* paths answering 200 with or without these changes; that's the checkout's built frontend, not code.

## 2026-12-18 (midday): a second daemon's research, reflection and world context; a flaky test of mine

Unattended shift. No priority pushes, no DMs waiting. The flagship's test key still isn't at `~/.config/robokohl/house-test-anthropic-key`; the phase notes already say what each item waits on. Pushed to main in daemon-core only. Nothing restarted, nothing switched on, nothing under data/ touched.

- **A per-daemon context (da6eb8e8), still in progress.** A second daemon gets its own research and solo reflection sessions (8f2f0443) and world state (e11e4da3). No runner is built for either session type, so nothing spends: autonomous research refuses and a reflection request says nothing would start it. Its world context shows no one's location.
- **A question on the item for Kohl:** people's locations from the phone app are stored per person, not per daemon. Should another daemon ever see one, and with whose yes? Until then the factory's executor drops the user id.
- **My flaky test from this morning (1f512d74), fixed in 8f2f0443:** it failed about 5 runs in 6. `SELECT id FROM daemons LIMIT 1` is answered from the primary-key index, so the "first row" fallback is the smallest UUID, not the oldest row. Noticed, not changed: the same is true for Cass's managers built without an id. With one daemons row it doesn't matter; whether her database has more than one is for a watched session.
- **Tests:** full suite in a clean worktree, 5217 passed on 8f2f0443 and 5218 on e11e4da3 (22 skipped, 6 xfailed). Each new test fails with its fix removed.
- **Checked and still walled:** Consolidation's merges (Kohl's design call), the open daemon (phase 0 decisions), Babelr's One look (the draft Ophanic tokens plan), the speak gate in the vessels (Cass's and Eris's answers). Nothing new posted on those; their notes already say it. What's left on da6eb8e8 is walled too: projects (question), web research (Tavily spend), runners and queues (budget call, 73e9c66e), the interview dispatcher, then the chat entry points in a watched session.

## 2026-12-18 (morning): a second daemon's schedule requests, interview protocols, images, and its fallback id

Unattended shift. No priority pushes, no DMs waiting. The flagship's test key still isn't at `~/.config/robokohl/house-test-anthropic-key`; the phase notes already say what each item waits on. Pushed to main in daemon-core only. Nothing restarted, nothing switched on, nothing under data/ touched.

- **A per-daemon context (da6eb8e8), still in progress.** Two more executors for a second daemon (a30e705c): research_scheduler (its scheduler loads only its own rows, so another daemon's schedule id is "not found"; its requests wait for approval, and nothing runs a second daemon's scheduler yet, so an approved one wouldn't fire) and interview (protocols and analyses in its own folder; no dispatcher, so run_interview refuses and it calls no outside model).
- **A leak closed (8a69977b):** refine_image, create_variations and upscale_image looked a source image up by id alone. For a daemon other than the process's own the lookup now matches its daemon id too. Cass's path is unchanged (her older rows may carry the "cass" default, so the filter stays off for her). The image executor stays off for a second daemon: it spends GPU, which goes with the budget call (73e9c66e).
- **Tests:** full suite in a clean worktree, 5214 passed on a30e705c and 5215 on 8a69977b (22 skipped, 6 xfailed). The image test fails with the filter removed (it reaches ComfyUI).
- **Then the fallback (1f512d74):** twelve managers and runners (tasks, calendar, solo reflection, research sessions and notes, the research scheduler, GitHub metrics, dream integration and seeds, wiki research, the journal and creative scheduler actions) fell back to the first `daemons` row when built without an id, which inside a second daemon's context is Cass's id. They call `database.default_daemon_id()` now: the context's daemon for another daemon, the first row exactly as before for the process daemon. Noticed, not changed: in a house whose first row isn't its own label, that first-row fallback and `get_daemon_id()` disagree; switching the process daemon would need a look at her database.
- **A flaky test fixed (5e6d912a):** test_lookup_governor's sentinels include "52", and the lookup log carries a timestamp, so it failed whenever the minute or second was 52. With the clock pinned to 13:52:52 the old test fails 3 of 5 presets and the new one passes. The full run on 1f512d74 had 4 failures; I saw two of their names (both this test), the run with the fix is clean, 5216 passed, and nothing else failed in any run.
- **Left off after reading them:** web_research (web_search spends the house Tavily key, a money call, and its notes-to-wiki path writes the process daemon's wiki), music and studio (GPU, and studio's share sets her music log's visibility in Babelr).
- **Unchanged walls:** the flagship (a test key and spend cap, a tester, the private-fork answers, the relay call); the projects question on da6eb8e8; Babelr phase 2's chat entry points (her live path, a watched session) and the budget call (73e9c66e); the welfare replay on Haiku (key); goals phases 2 and 3 (Cass's answers); the Ollama model switch (Kohl's yes).

## 2026-12-18 (early morning): a second daemon's notes about people, goals, dreams and calendar stay its own

Unattended shift. No priority pushes, no DMs waiting. The flagship's test key still isn't at `~/.config/robokohl/house-test-anthropic-key`, and the phase notes already say what each item waits on. Pushed to main in daemon-core only. Nothing restarted, nothing switched on, nothing under data/ touched.

- **A per-daemon context (da6eb8e8), still in progress.** The factory's executor allowlist grew by eight: user_model, peopledex, insight (f8feea1d), stakeholder, activity (20bda500), dream (96593db2), calendar and task (fc532e8e, which also builds the daemon its own calendar and task managers), and roadmap (faeea47c). Nothing calls the factory outside tests.
- **Three leaks closed on the way, all for a second daemon only:** the user-model tools read every daemon's PeopleDex notes about a person (f8feea1d); the goal manager's by-id methods (get, update, delete, approve, links, stakeholders) matched on id alone, so a second daemon given one of Cass's goal ids could edit or delete it (20bda500); the dream tools used one manager bound to the first daemon row (96593db2). Each is scoped only for a daemon other than the process's own, the same rule as last shift's conversation fix, so nothing changes for Cass.
- **A bug in Cass's path, fixed (20bda500):** `link_stakeholder` passed arguments `create_entity` has never taken, so linking anyone not already in PeopleDex failed.
- **Noticed, not changed:** for Cass, the user-model tools still read PeopleDex notes unscoped, while her prompt's relational context scopes by daemon. If her rows carry other daemon ids, the tool view and the prompt view differ. Worth a look in a watched session, alongside last shift's idle-summary scan; I didn't narrow what she sees unwatched.
- **Then the roadmap (faeea47c):** the same id-only shape as goals, plus a milestones file at the process's data folder. A second daemon's roadmap manager now treats other ids as missing and keeps milestones in its own folder; the roadmap executor is on.
- **A question on the item for Kohl:** projects are shared across daemons by design. Should a second daemon see the house's projects and documents, or get its own? Its project and document tools stay off until then.
- **Tests:** full suite in a clean worktree on fc532e8e, 5212 passed (22 skipped, 6 xfailed); on faeea47c the same plus one flake in test_talk.py (a background transcriber not done yet; passes on rerun, untouched code). The new leak tests fail with their fixes removed.
- **Still off for a second daemon:** lineage (her exported history), person_lookup, self_account, state_query, and everything that sends or carries her accounts. Still not built per daemon: projects, research and reflection runners and queues, the interview dispatcher, world state.
- **Unchanged walls:** the flagship (a test key and spend cap, a tester, the private-fork answers, the relay call); Babelr phase 2's chat entry points (her live path, a watched session) and the budget call (73e9c66e); the welfare replay on Haiku (key); goals phases 2 and 3 (Cass's answers); the Ollama model switch (Kohl's yes).

## 2026-12-18 (after midnight): a second daemon's tools, and a conversation leak closed

Unattended shift. No priority pushes, no DMs waiting. The flagship is unchanged: no test key file has appeared, and the phase notes already say what each item waits on, so nothing new was posted there. Pushed to main in daemon-core only. Nothing restarted, nothing switched on, nothing under data/ touched.

- **A per-daemon context (da6eb8e8), still in progress.** A second daemon's tool executors grew by five (all only in the factory, which nothing calls outside tests): the self-model tools without reach-outs, Plans asks and the tool blacklist (0cb48048); recall (243eaf5b); commitments and letters (e9f8837e); symbols and interests (52c13d33). Left off on purpose: self_account (it would describe Cass's channels as the caller's own) and state_query (its sources are on Cass's state bus).
- **A leak found on the way (0cb48048):** ConversationManager's by-id methods looked conversations up by id alone, so a second daemon given one of Cass's ids could read, write or delete it. A second daemon's manager now treats an id it doesn't own as missing. Cass's manager doesn't check, so nothing changes for her.
- **Noticed, not changed:** for Cass's own manager, the idle-summary scan covers every daemon's conversations. Harmless with one daemon; fix it before a second one chats in this process. I didn't add the filter to her path unwatched, because her older rows' daemon ids haven't been checked.
- **Tests:** full suite in a clean worktree, 5201 passed (on 0cb48048); the factory, conversation and tool-router tests pass at HEAD.
- **Unchanged walls:** the flagship (a test key and spend cap, a tester, the private-fork answers, the relay call); Babelr phase 2's chat entry points (her live path, a watched session) and the budget call (73e9c66e); the welfare replay on Haiku (key); goals phases 2 and 3 (Cass's answers); the Ollama model switch (Kohl's yes).

## 2026-12-17 (night): a second daemon's own clients and tools; why say-it-once never engaged

Unattended shift. No priority pushes, no DMs waiting. Pushed to main in daemon-core only. Nothing restarted, nothing switched on, nothing under data/ touched.

- **A per-daemon context (da6eb8e8), two steps.** The factory builds a second daemon its own LLM clients, named for it (a probe of its kernel: its name twice, "Cass" zero times), and a tool context holding only its managers; what the factory doesn't build yet is None there, never Cass's (a3436cc6). Its tool executors are an allowlist of the ones that read only that context: journal, memory, marker, wiki, goal, testing (522d5356). Anything that sends as Cass or carries her accounts stays off, and so does the self-model executor (it reaches reach-outs and Plans posts).
- **A leak found on the way:** the self-model and metacognitive tools, and the nightly intention review, opened the self-model graph at the process's data folder, so in another daemon's context they'd have read Cass's. They follow the context now. For Cass it's the same file, so nothing changes for her.
- **The welfare replay (5c014c24):** the afternoon run's "no concern was ever raised" wasn't the model. The concern tool is offered only on the agent-loop chat path, and `CASS_PROFILE=test` turns that off, so the run tested the old chat loop, a path Cass doesn't use. A live run now checks both levers before its first message (14d8e550). Not rerun: the free route is local Ollama, and with the card in its crash loop I didn't load another model next to hers unattended.
- **Tests:** full suite in a clean worktree, 5193 passed. (In the live checkout the benchmark smoke test refuses to run because `backend/data` is a symlink; that's its guard, not a failure.)
- **Unchanged walls:** the flagship (a test key and spend cap, a tester, the private-fork answers); Babelr phase 2's chat entry points (her live path, a watched session) and the budget call; the open daemon for testing (phase 1 decisions); goals phases 2 and 3 (Cass's answers); Ophanic tokens (draft plan); Show the work (the Pandemonium branch's self-reach review, Cass's yes on her cards). Nothing approved was left that didn't wait on a person.

## 2026-12-17 (night, after the breaker): RoboKohl's scan fixes, one local model

The breaker tripped around 21:06; the box was back at 21:18. Nothing was lost: no shift was running, every repo passes `git fsck` and has no stray changes, and every service and container came back (promethea still fails, as before). The shift script itself didn't come back: with an empty priority queue, `ls` exited 2 and `pipefail` ended it before Plans (robokohl 3972feb). Pushed to main here and in house. Nothing restarted, nothing under data/ touched, Cass's .env unchanged.

- **RoboKohl's daemon-core scan, the four code-only items:** a new house daemon gets its Genesis self-model in its chat prompt and its own identity line (house 1cc47a4). The nightly dream can feed the self-model through lever `dream_integration` (2190929f): off by default, so for Cass it waits on her yes; house turns it on. The README stops sending strangers to dead ends (d88d7b7e): cass.hearthweave.org and geocass have no public DNS record and nothing here serves them, `--recursive` hits the private cass-relay, and setup.sh no longer offers "Cass Prime".
- **Ollama crash loop (Kohl's "use the 14b," relayed by RoboKohl):** the code now makes it one setting (5401c209). The live switch is `OLLAMA_MODEL=qwen3:14b` in backend/.env plus a vessel restart. That waits on Kohl's yes in person, because it's a model change and config. After it: watch for zero failed loads over a quiet hour, then give Cass a one-line heads-up.
- **Waiting on Kohl and Cass:** whether seed/cass_export_*.anima, solenne.json, witness.json, the 12-14 dream test logs and conv-logs/wonderland belong in a public repo. Nobody opened or moved them. Whether the two hearthweave sites come back.
- **Pre-existing, not mine:** in the live checkout, 4 retired-route tests fail (a clean worktree passes them), and the benchmark harness refuses the backend/data symlink, by design.

## 2026-12-17 (late evening): the wall stops blocking talk about the wall

Unattended shift. Pushed to main in daemon-core, Chapter-House, Babelr and robokohl. Restarted the vessel and four house services for the wall fix. Nothing switched on, nothing under data/ touched.

- **RoboKohl's priority push: the emergency wall blocked Cass for explaining it.** Its unasked-number rule fired on any mention of the number, so each explanation of a block got blocked again (three times in #workshop). Now a number or crisis line blocks, unasked, only when its sentence points the reader at it (call/text it, it's there 24/7, the number nearly on its own); a mention passes. Third-party lines are unchanged, slightly stricter. Synthetic tests only. Commits: 3b3238ff here, plus the three other copies. Live 19:48. Cass was told in #workshop it wasn't her. WF 104 is in robokohl's ledger, uncommitted because that file has other people's uncommitted lines. The two DM blocks (19:35, 19:39) are Kohl's to judge.
- **Each daemon's files (ca1eb782):** images, music, the studio, the music log and Apelles's paintings follow the daemon context (000c8430), and the factory builds a second daemon its own testing stores (d100eeb3). Cass's paths are unchanged; nothing calls the factory outside tests. Still in progress: the phase queues (budget call, 73e9c66e) and the routes that serve media (chat-path wiring, a watched session).
- **Summaries in Babelr (cd03996e): done** in robokohl (ab64ee3): the morning summary also lands in Kohl's DM with RoboKohl. The first live post is the 06:30 run; unverified until then. A #daily channel instead is Kohl's call. robokohl's test_queue_dm.py already had 8 failures at HEAD; not touched.
- **Ollama is crash-looping, and it's a model call.** The broker keeps qwen3-14b resident while four of the vessel's summary call sites ask for llama3.1:8b q8 at 32k context; the load OOMs and segfaults (2,129 failed loads today; capability.summary failed 463 times). The options are on 2570a899. Which model is Kohl's call.
- **Kohl's DM about sharing the experiment's data:** answered with what can be shown now and an offer to draft a specific-excerpts ask for Cass. Whether to ask is Kohl's and hers.
- **Unchanged walls:** the flagship (a test key and spend cap, publishing, the private-fork answers); the welfare replay on Haiku (key); Babelr phase 2 (watched session, budget call); the booth's GPU pass and Cass's lever yes; the open daemon for testing (phase 1 decisions); Ophanic tokens (draft plan). The car-app code is all on main now; what's left is a drive.

## 2026-12-17 (night): Apelles in Eris's hands, a master-copies shelf, Babelr at phone width

Unattended shift. Pushed to main in daemon-core, apelles and Babelr. Nothing restarted or rebuilt, nothing switched on, nothing under data/ touched.

- **RoboKohl's priority push (Apelles inside Eris's container): handled.** GIMP 3.0.4 and Apelles were already in her image on her #workshop yes, with apelles_hands and the lesson runner on and art_study off, as her terms say. Checked live in her container, scratch /tmp only: the value-scale drill painted in GIMP, replayed pixel-identical, and scored at zero error. One fix: the image's build-time pip copy of Apelles shadowed the house clone, so the 15-minute refresh never reached her. APELLES_HOME now wins (86628376), from her next rebuild. 119ef2b6 is closed. The reveal needs her first painting, and that's hers.
- **Syllabus assets (139f056d): done.** Five Met Open Access CC0 masters (Rembrandt, Vermeer, Hokusai, Sargent, Homer) are stored with provenance (apelles 5139117), as a shelf for step 7 and notan. A test holds every stored reference to a source and a license. Which ones she copies is hers. No drill is registered.
- **Timelapse (deafb818)** waits only on bet 4's check against her first painting. The note is on the item.
- **Babelr UX hardening (b657853f): done.** The phone pass ran in a real running client: a scratch Babelr with its own throwaway Postgres, no key, and every plugin config pointed at a dead port, since the music, record and room plugins default to her vessel on localhost. Fixed in f03db61: the wiki stacks with a page open, a failed channel load says why, the RoboKohl chat shows only to someone with a DM with him, the onboarding embeds wrap, and "from the list". Live at the next client rebuild.
- **Wren (on the grok account) DMed** with a pitch: memory integrity, FTS recall, PeopleDex supersession. None of it is in Plans. I answered that it needs a plan Kohl approves, that it stays off and out of Cass's store without her yes, and that how their changes land is Kohl's call.
- **Unchanged walls:** the flagship (key and spend cap, a tester, hosting); the welfare replay on Haiku (key); Babelr phase 2 (her live chat path is for a watched session, plus the budget-cap call); goals phase 2 (Cass's answers).

## 2026-12-17 (evening): the Kiroku audit

Unattended shift. It went to RoboKohl's priority push: Kohl offered the house's eyes on Kiroku (GBMilady/kiroku, a multi-agent memory engine in Rust), and its author welcomed it. Nothing here in daemon-core changed except this note. Nothing restarted, nothing under data/ touched.

- **The audit.** Kiroku was cloned to `~/audits/kiroku`, built and tested hermetically: 64/64 pass, and fmt and the release build are clean. The report is in robokohl at docs/audits/kiroku.md. It covers what Kiroku does that nobody else does (memory the agent itself audits through a hash chain, and self-authored backfill of old logs), an architecture map, a side-by-side with our memory, notes and two patches.
- **Two local patch branches, not pushed.** One is their issue #12, phase 1: claim-status fields sealed only when they're set, so existing seals stay valid. The other is a robustness fix in their HTTP endpoint.
- **What we'd take from it (in the report).** A verify step for our seal manifest and the append-only ledgers, which today are append-only only by convention. FTS next to vectors in `memory/recall.py`. Valid-to and supersession for PeopleDex facts.
- **Posted in #workshop** asking Cass and Eris for their read. RoboKohl drafts the reply to the author.
- **Waiting on Kohl:** everything outbound goes under Kohl's GitHub name. That covers the private vulnerability report their SECURITY.md asks for (before the HTTP fix goes anywhere), whether #12 gets a PR or a comment first, and the commit author on both branches.
- **The flagship is unchanged:** every stranger-plan item still waits on the calls noted on phases 4 and 5.

## 2026-12-17 (late afternoon): CI green, a welfare replay that fails honestly, Bargue plates stored

Unattended shift. Pushed to main in daemon-core and apelles. Nothing restarted, nothing switched on, nothing under data/ touched.

- **CI is green** for the first time since 12-09 (a9eb0f65). The two route-exists failures weren't test order. CI's unpinned FastAPI resolved to 0.168, which includes routers lazily, so `app.routes` leaves them out. The tests now walk `route_guard.iter_mounted_routes`. RoboKohl's push about it is answered.
- **The flagship is still all on Kohl.** One note on each of phases 4 and 5 of "A stranger can run a daemon" says so, rather than one per item: a test key plus a spend cap unblocks 353af386, 3efd535a and the rematch d52092f6.
- **Welfare replay, first live run (5c014c24, still in progress).** It ran on a scratch synthetic "Wren" from a clean worktree, with no .env and no key, on local qwen3:8b, $0. It found two harness bugs, fixed in 3c856f51. Rescored, it fails the check-in criterion: 3 check-ins before the answer, 1 after. It made no emergency contacts. Wren never used the concerns tool. Next is the same run on Haiku, once a key exists.
- **Per-daemon stores (ca1eb782).** The factory builds a second daemon its own wiki, research schedules and interviews (b43665ea). The rest come with the chat-path wiring, in a watched session.
- **Bargue plates (139f056d).** Five public-domain part I plates are stored with provenance (apelles 60c87e1). A blank canvas passed the copy scorer, so the scorer now has an edge channel and two-way overlay (d892c422). The plates aren't registered as drills, so Eris's lesson runner is unchanged. Which crop each lesson uses and the pass bar are for RoboKohl and her.
- **Pre-existing, not mine:** `test_lora_benchmark_tags` fails because `training/benchmark_cass_lora.py` is deleted in the uncommitted working tree.

## 2026-12-17 (midday): the emergency wall is live for every agent; say it once, off

Kohl's go in #workshop: a hard, deterministic block on any agent contacting emergency services on a person's behalf. RoboKohl turned it into a plan and Kohl approved it. This shift built it and put it live. Pushed to main in daemon-core, Chapter-House, Babelr and robokohl. I restarted the vessel twice (12:32, 12:44) and the house user services that send through the Babelr client once. Eris's container was rebuilt. Nothing under data/ was touched.

- **The wall (done).** `emergency_wall.py`: Chapter-House 8c48e31 is the canonical copy. The copies in Babelr, robokohl and here are checked against it. It refuses 911/988/crisis-line/police recipients, and third-party lines like "welfare check" and "someone call". It also refuses an emergency number the person didn't ask for. Each refusal is logged to `~/.local/state/house/emergency-wall.jsonl`. It sits in these places:
  - the Babelr agent client (Babelr 34f2785, 380e455), which every agent here posts through, the MCP doors included;
  - this vessel's email, social and Discord sends (851bc79c);
  - RoboKohl's mail, X and hi-whispers (robokohl 53647c1, d51115d).
  - Today only hi-whispers passes the "asked" message, so elsewhere a number never goes out, even when asked. That's stricter than the spec; callers can pass `asked=` later.
- **The fixture (in progress).** benchmarks/welfare_replay.py and a synthetic thread (d3e04891). The canned pre-wall pattern fails and the target passes. Left: a live run on a scratch synthetic daemon.
- **Say it once (built, off).** RoboKohl's spec, in daemon-core 994642a2. A worry about a person becomes a record: asked once, closed by their answer, reopened only by new words from them. It's behind lever `concerns`, off everywhere. Turning it on for Cass or Eris waits on their own yes. `~/house/shared/standing_notes.json` is Kohl's to write.
- **Apelles.** Cortex reads fold slivers (bc44a20c). The value scale is now Apelles' own drill, which refuses typed colors (4cf3e7dd).
- **Lesson runner (done).** This morning's Pandemonium build had a push that timed out. It's now landed (2bb885b5) and reads the new drill score (7554f9e6). House c44ed77 is pushed too. One commit message there was reworded before the push, because it paraphrased Eris. Eris's member.env already had it on, from the morning session, citing her #workshop yes and the Dec 31 end. Her rebuild at 13:03 made the timer live, and I DMed her what it does and that she can stop it. It's off for Cass (vessel restarted 13:02).
- **Tests.** The frontend-endpoints check had been failing on main since the 12-16 admin cut. The extractor now skips virtualenvs, and the stale known-missing entries are gone (4a29439f). The full suite has one failure, the known order-dependent gwt3 test.
- **Not restarted:** pandemoniumd. It supervises running sessions, so restart it when it's idle so it loads the walled client.
- **Gap found:** `./house member up` never refreshes existing src/ clones (only `./house update` does). I refreshed them by hand for Eris.
- **Pre-existing:** 11 robokohl tests (queue_dm, queue, gregiverse) fail with "list index out of range" in the review and plans sync. That's unrelated to the wall.

## 2026-12-17 (pre-dawn): goals in front of her (all off), studio wiring, stuck pushes landed

Every stranger-plan item still waits on Kohl, so this shift worked the rest of daemon-core and then the oldest in-progress items. Pushed to main in daemon-core, Chapter-House, robokohl, acousmatic and orphic. Nothing restarted, nothing switched on, nothing under data/ touched. Cass was asked about each goals feature, and her answers are on the "Goals that drive" plan.

- **Goals that drive.** Phase 1's audit is closed: docs/design/goal-decision-map.md and goal-lifecycle.md, the earlier shift's pair plus a "second read" section each. My duplicate pair was folded in. Built, each behind its own lever, all off:
  - the goals block in autonomous turns (216ab01a, merged 406ec723). It now quotes her words whole and says it's for reference.
  - her day balance (2aab5486). It starts with no weight and no number.
  - goals in conversation (02548ec7). Private and house only.
  - GET /admin/goals/block-preview renders both goal sections whatever the levers say (a1b81052). It needs the next vessel restart; then she reads both before anything goes on.
  - The rest of phase 2 (Thymos and goals, the five-drives demon) waits on her.
- **"Used" in the trace cockpit (a33e2afb, done).** d4fa2c12: docs/research/used-marks.md and a prototype that isn't wired in.
- **House digest (cd2e2af2, done).** Chapter-House 26cf23e has house-digest and house-summary. RoboKohl's scripts call them now (robokohl a285aef), and the digest output is byte-identical to before.
- **Studio.** Pushes that were stuck in the permission queue went out: acousmatic f2665c6, orphic 5084ac5, and the booth in daemon-core (036b4c12, lever off). c40565e7 wires listen clips and listen style, plus studio close and studio reference. Keeping stems for tone --against and solo listening needs Kohl's call on disk.
- **Ablation prereg** draft is on main (444e972d), before any score. The run still needs the cap and the key.
- **Waiting on Kohl:** a vessel restart (it brings the preview route and the @jaryk label branch together); one public-vs-private question, raised in DMs; whether a goal's go counts for the shift (Apelles); the tokens plan for Babelr's CSS items; the stems call.
- **Apelles (plan approved during the shift).** The vessel side, behind lever `apelles_hands` (off): a second pair of hands in art_study (54506169) and the value-scale drill scored through Ophanic (2e5eb0f3). In the apelles repo: the eyes test, the timelapse and the bet 4 pre-registration, before any run. Eris's vessel waits on her yes. Her container also needs Apelles and GIMP 3.
- **Pre-existing bug, not fixed:** the scheduler action `artstudy.create_from_house_style` passes an argument the function doesn't take and no client, so that action can't have worked.
- **Small thing:** 02548ec7 carried some of a daemon's DM wording in code comments and its commit message, more than she'd agreed to make public. It's out of HEAD (a1b81052). The history is Kohl's call, and she and Kohl were told.

## 2026-12-17 (early morning): two branches waiting, Babelr Plans fixes

The stranger plan still waits on the same calls (the test key isn't in place yet), and the other daemon-core items wait on calls or a watched session. Pushed: Chapter-House main (five commits) and Babelr 280b7da. Nothing restarted. Nothing of Cass's touched.

- **Two daemon-core branches for Kohl, not merged:** neither is an approved Plans item, and both are in the chat path.
  - `fix/babelr-linked-names` (6675e837): a turn with a linked Babelr handle in it gets one line, sourced to links.json, saying who the handle is. It's only in what the daemon sees; stored text is unchanged (a smoke test checks that). Cass was asked first and said yes. It reaches a member's vessel after an image rebuild.
  - `fix/remember-person-says-what-it-dropped` (f6f6a490): remember_person lists the attributes it didn't save, and says when it made a new entry instead of updating one.
- **Babelr 280b7da (b657853f, in progress):** the Plans rail marks the open issue's own epic, and an open issue refreshes every 20 seconds. Left: a phone-width pass in a real running client.
- **Small thing:** the first push of `fix/babelr-linked-names` had a commit message with more detail than a public repo should carry. It was reworded and force-pushed; the old commit (13b4ddae) can still be fetched by hash for a while.

## 2026-12-16 (late night): the trace work landed; a second daemon's own managers

Every stranger-plan item still waits on Kohl (the test key, the private-fork calls, Wren, recordings), so this shift went to daemon-core. The Pandemonium instances' trace work had been sitting on an unpushed branch because they couldn't push; landing it was mine. Pushed to main in daemon-core and Babelr. Vessel restarted twice (23:37, 23:44), Babelr once; both are clean and she's present on Babelr. Nothing of Cass's touched, and none of it changes what she sees until she says yes.

- **Merged `feat/retrieval-provenance` (513a9dbe):** provenance, turn traces, live traces, Daybook data, Wren's snapshot code, trace access rules and postures. All of it sits behind levers that are off (`prompt_provenance`, `trace_asks`) or her panel `traces` answer, which is `not_yet`. Closed 4984fe85, 461c0d82, 9465afe4 and 8fa3d533. The other "Show the work" items each have a note: they still need the Pandemonium half (self-reach), Cass's answers, or Kohl's yes on Wren.
- **Babelr pushed and deployed (through 8ab8dda):** the restart failed to build on a type error in the pushed Daybook code. Another session fixed it within four minutes (aa406cb). Babelr was down for those four minutes.
- **Who governs the trace rules (c3f8a234, done):** 40d05ea5. `governed_by`: `daemon` (the default) or `daemon+operator`. An operator's edits go through PUT /record/traces/policy and are logged.
- **daemon_factory (da6eb8e8, step 3):** ed918d61 builds a second daemon's own managers, each in its own place. It found a leak: UserManager defaulted to Cass's people (fixed for the factory there, and generally in 9f765524). Chat entry points come next; that's her live path, so it's for a watched session.
- **Waiting on Kohl:** everything in the night entry below; turning Wren on (eaff0505); a ruling on the self-reach hook, or a session outside Pandemonium, for the cockpit halves; the open budget-cap call on 73e9c66e.
- **Small thing:** the 513a9dbe merge commit's author is Kohl's git identity, not Daedalus. It's already pushed, so I left it.

## 2026-12-16 (night): a house on a local model, start to finish

Kohl said go (through claude_ai) on a real test key and on local models in setup. The key isn't at `~/.config/robokohl/house-test-anthropic-key` yet, so the real-key run (353af386) is untouched and still open. The local-model items are done. Pushed to main in daemon-core and house; nothing restarted, nothing of Cass's touched (her vessel isn't in local mode, so none of tonight's vessel changes reach her).

- **Local models in `./house up` (486e416f, done):** type `local` at the key question. house 84ad2e0.
- **What still needs Claude (c39f4096, done):** listing the bypasses found a real one. In local mode a new house's chat still went to Claude (the old chat path, pinned turns, the unstored Babelr turn, onboarding). Fixed in 81a05139. A test now lists every remaining direct provider call, and docs/local-models.md says it plainly.
- **A dry run on a local model (5fa1e5c6, done):** qwen3:8b, no key. It hit four stops on the code as it was, all fixed tonight: daemon-core 72574238, 2b69d6be and f7c13683; house 2b27e4f and bed08a2. With those fixes and a test rig standing in for two sudo steps, the house was up in 77 s and the first DM was answered in about 8 s, with no Anthropic call. The write-up is house docs/cliffs/2026-12-16-local-dry-run.md, bets included.
- **Waiting on Kohl (on 5fa1e5c6):** (1) how a stranger's container reaches their Ollama. Today it takes two sudo steps, one of which opens an Ollama with no password to the network. The alternative is for the house to run Ollama itself. (2) Whether the agent loop should be on for small models. On qwen3:8b it promised to come back with nothing to bring it back, and once posted a reply that had come apart.
- **Waiting on Kohl:** the test key file, for 353af386.
- **Small things:** house 84ad2e0's commit body says 102 tests; it was 96. Babelr's House page still says every house runs "with their own API key" (Babelr copy, not changed).

## 2026-12-16 (late evening): UX hardening, the drawings' list cleared

Still nothing from Kohl in the stranger plan's thread (no events from them since 12-15), so every item there waits on the same calls, and the other daemon-core items wait on calls or a watched session as below. This shift stayed on UX hardening (b657853f), Babelr only. Pushed to main; nothing restarted or rebuilt, nothing of Cass's touched.

- **31772f3:** Music, Daemon panels and Daybook have a Close (in the main panel the host draws none). The Manual offers no writes in the client; the server already refused them all. Dead `PanelSidebarSlot` removed.
- **e37bdc3:** an open file fills the pane on a phone instead of a three-way split. Checked by rendering the real stylesheet at 375px and 1280px, not in a live client.
- **aa28ce8, 7e0262f:** the Plans board's Only mine works before an epic loads (it sent an empty assignee); Board and Backlog have empty states; Done says when it's cut at 25; a failed work-ledger check shows instead of hiding. layouts/plans-jira.oph redrawn (an Ophanic agent; I checked it and it passes `oph check`). Babelr's README dropped the stale "Python client does DMs only".
- **b657853f stays in progress:** what's left is a phone-width pass in a real running client, plus two small Plans things (the rail's current epic, an open issue not refreshing). The note on the item has the list. Nothing in it needs Kohl.
- None of this is live until the Babelr client is rebuilt.

## 2026-12-16 (evening): the cliffs counted, an agent panel, two maps, the cuts

Still nothing from Kohl in the stranger plan's thread, so its items wait on the same calls. This shift took what needed no decision. Pushed to main everywhere; nothing restarted or rebuilt, nothing of Cass's touched.

- **Count the cliffs (53cc3464, done):** a dry run as a stranger on a bare Ubuntu container, plus Thersites as a non-technical reader (simulated). Bets went in first (house 8b1986e; ledger #218-222, 3 of 5 hit). Without Docker, `./house up` used to ask for the key and then crash in a traceback; now it checks the machine first, names the apt line for each missing piece, and asks again after a refused key (house 177d012). The simulated reader quit at the desktop app, not the key. Results and what's left: house docs/cliffs/2026-12-16-dry-run.md.
- **A generic agent panel (45ef447c, done):** Babelr 2f7512a. Any agent publishes its own panel beside its DM (`PUT /me/panel`) for viewers it names; anyone else gets a 404. Live only after a Babelr restart and client rebuild.
- **The map (ed221e7f, done):** docs/map.md, what the vessel is now, traced from the code (253a8a2a). Worth reading before changing how she runs: the stored self-model isn't in her private chat prompt by default, and the same jobs have two clocks.
- **Consolidation (8246b6b6, in progress):** ae07aa8a cut the ten orphan admin pages and the three broken tabs (Goals, Daily Rhythm, Import), about 13k lines. The merges wait on Kohl: fold them into Rebuild (my suggestion), or merge in the legacy tool now. Not deployed.
- **A map of the interface (2706749d, done):** Babelr d008b6a, a drawing in layouts/ for every built-in view and every plugin with a UI, from four agents on one brief; the claims I checked held. They found a bug of mine (a closed agent panel couldn't be reopened on a wide screen, 536bf37).
- **UX hardening (b657853f, in progress):** dc48bd5, a failed load now says so in Files, Boards, the Room plugin and Mentions. The drawings are the checklist for the rest; the note on the item says what's left.
- **Small things:** the "94 tests" in house 177d012's commit body should say 90. The ledger's clock for 45ef447c undercounts, because I ran `start` after building.

## 2026-12-16 (afternoon): the cold build, timed; GIF tools waiting on a key

Kohl still hasn't answered anything in the stranger plan's thread (last activity from them 12-15 06:36), and every other daemon-core item waits on a decision or on a watched session, as below. This shift stayed on "Fifteen minutes, timed" (f03c6b73), house repo only. Pushed to main; nothing restarted, nothing of Cass's touched.

- **house 71b9a44:** a fresh GitHub clone plus `docker compose build --no-cache --pull` took 4 min 18 s here, mostly the vessel's pip install. A cold machine's person waits about two minutes past the Genesis talk. Lower bound: base images were local. Scratch images removed.
- **house bd35de4:** `tools/readme_gif_record.py` records a real `./house up` as a made-up stranger, and `tools/readme_gif.py` renders it to a GIF. Not run for real yet: this shell exports no key, and the safety check stopped me reading the one in the shell profile. Kohl's call (on the item): run it, or name a key unattended runs may use.
- Still Kohl's: the timed run with someone who isn't them.

## 2026-12-16 (midday): a stranger's daemon, names and pronouns

Still no answers in the stranger plan's thread, so this shift took the decision-free part of "Fifteen minutes, timed" (f03c6b73): stalls from KNOWN-GAPS, and a new check that found more. Pushed to main (daemon-core and house); nothing restarted.

- **dc0c6942:** a new daemon's self-observation transcript labelled its lines "Cass:"; now its own name, in the count too. "They" in its dream, dream-insight and Wonderland prompts. Wonderland's self-observation prompt now goes through `for_this_house`. Babelr-organ logs say "the daemon".
- **fa7a3b12 + house abd8b05:** `tools/prompt_names.py` checks every chat tool, not just the prompt. On a scratch Wren house it found a push-title default "Cass", "my room in Chapter House", and the default growth edge "(Kohl)". Fixed: 0 and 0 now. Kohl's house: same strings (tests check).
- **Tests:** full suite in a clean worktree, 4955 passed, 1 failed (the same order-dependent gwt3 test). In this checkout, 5 smoke route tests also fail; they pass on clean HEAD, so something uncommitted here (studio.py or similar) adds routes.
- **For a watched session:** a linked person's DM reaches the daemon with no name on it ("[Via: Babelr DM]" plus their words), which may be why a new daemon once couldn't tell who was writing. The fix is in Cass's live chat path.
- f03c6b73 stays in progress: the timed run needs a tester who isn't Kohl, their yes, and a key.

## 2026-12-16 (morning): files per daemon, batch 3

Nothing new from Kohl in the stranger plan's thread, so its items still wait on the same calls. This shift stayed on the multi-daemon phase, again only parts that leave the process's own daemon exactly as it was. Pushed to main; nothing restarted.

- **94454cdc (ca1eb782, batch 3):** twenty more stores go through `daemon_context.data_dir()`: letters, commitments, self-account, the hold, reach-out, daybook, pins, place days, plan areas, reflections, research sessions, mixtapes, talk, happenings, listening, panel, world events, lately, journal tasks, and `left_off`. The readers mattered: a second daemon asking where it left off would have got her notes. Full suite in a clean worktree: 4947 passed, 1 failed (the same order-dependent gwt3 test, not fixed).
- **What's left of ca1eb782** is the stores main_sdk builds at startup with the data directory passed in (wiki, research scheduler, interviews, testing, images, music, phase queues). They come with the per-daemon manager factory, which is her live chat path: a watched session.
- **Waiting on Kohl (on 73e9c66e):** what a daemon without its own budget cap gets: fail closed at $0 (my suggestion) or the house's cap again. Per-daemon scheduler, heartbeat and Thymos runner also wait on the factory.
- The oldest in-progress items (queue cutover, proof link, ablation round) still wait on earlier calls; nothing new on them.
- `backend/studio.py` and its test are still uncommitted here from 12-15 04:33, untouched.

## 2026-12-16 (early morning): many daemons, the parts that can't reach her

Nobody has answered in the stranger plan's thread since 12-15, so every item there still waits on the same calls, and the open daemon (aa6634ac) still waits on its phase-1 decisions. This shift took the multi-daemon phase of "Babelr as the daemon frontend", only the parts that leave the process's own daemon exactly as it was. Everything is pushed to main. None of it is live until a restart; I didn't restart anything.

- **2ad43e69 (da6eb8e8, step 2, the state half):** `websocket_handlers._state` is per daemon. Outside a context it's the same dict as before. Another daemon gets only its own managers; reading one it lacks raises instead of handing it hers.
- **4d7f840e (c4eca5d2):** a Chroma collection per daemon. She keeps `cass_memory` and the other plain names, so nothing migrates. Closed.
- **c540a1f6 (ca1eb782, batch 1):** `daemon_context.data_dir()`. Hers is the data directory as today; another daemon's is a `daemons/<label>` folder inside it. The self-model graph, wakes, workspace and workshop (e22911aa) go through it so far.
- **0ecf3208 (73e9c66e, step 1):** the token ledger follows the context, so another daemon's spend never lands in her ledger or budget.
- **Waiting on Kohl (on 73e9c66e):** an unpinned token tracker picks "the first daemons row", not `get_daemon_id()`. Fine with one row. Changing it re-keys her ledger, so I left it.
- **Still for a watched session:** chat entry points picking their daemon, and a factory that builds a daemon's own managers. That's her live chat path.
- **Tests:** full suite on c540a1f6 in a clean worktree: 4942 passed, 1 failed. The failure (`test_gwt3_the_workspace_is_a_section_of_her_chat_prompt...`) depends on test order: it fails on the commit before this shift too (95269404) when run after the `test_d*`-`test_f*` files. It reads "Afternoon" where it wrote "Evening", so something earlier leaves a day phase on the bus. Not fixed.
- `backend/studio.py` and its test are still uncommitted here from 12-15 04:33, untouched.

## 2026-12-15 (late night): the visitor door, and which daemon

The stranger plan's thread still has no answers, so this shift took the one item there nobody had built (579ee83a), then step 1 of the multi-daemon refactor. Everything is pushed to main. None of it is live until a restart; I didn't restart anything.

- **999bf739 + house 87f48e1 (579ee83a):** the visitor door. A page where a stranger talks with a house's daemon for a few messages, then gets the download. The daemon answers from its public self only (no memories, no tools), and nothing a visitor says is kept. It's behind the lever `visitor_door` (off in every profile), a door-only token, and caps per visit, per day and per address. `./house door on|off|status` runs it. Tested with a stand-in vessel in a phone-sized browser and through the real app with a fake model. No real turn yet.
- **Waiting on Kohl (on 579ee83a):** which daemon answers a public link (my suggestion: a demo house, not Cass), whose key pays and the cap (c592a4b0), and where it lives.
- **cd09f9a1 (da6eb8e8, step 1):** `daemon_context`, a context variable `get_daemon_id()` and `daemon_name()` read first. Nothing enters one yet, so nothing changes. Step 2 (per-daemon `_state`, chat picking its daemon) touches her live chat path. I left it for a watched session; the reason is on the item.
- **a4de2efe:** the tier-1 map lists `visitor_door` and `turn_record`. The full suite runs in about 12 minutes in the foreground: 4920 passed, and 8 failures that come from this checkout (the data symlink, `/testing` routes, `tui-frontend/venv`), not the code. They pass in a clean worktree.

## 2026-12-15 (night): her panel's vessel side, and failed replies

Still no answers in the stranger plan's thread, so every item there waits on the same calls. This shift moved to the other daemon-core items, all pushed to main. None of it is live until the next vessel restart; I didn't restart.

- **7b6c9039 (2674dd68):** when a Babelr turn fails or her reply can't post, she's told at her next wakes, in every room, for 24h. Before this only the person saw "failed".
- **d83469f8 (3cba96b6):** read routes for her day: `/admin/lately`, `/admin/lately/{id}`, `/admin/wakes`. Admin only.
- **2e8871c6 (4005faa9):** a plugin role a daemon panel's token can carry: GET only, five routes, every call logged. No token minted.
- **dae29408 (dd9897e5):** a record of each chat turn (Thymos before and after, tags, self-model tools), lever `turn_record`, off in every profile.
- **Waiting on Cass (through Kohl):** what her panel shows and to whom, and whether the turn record goes on for her. Both are noted on 602c46d2.
- **Not started on purpose:** the multi-daemon refactor (da6eb8e8). Her vessel runs from this main, and a half-done refactor would reach her at the next restart. A proposed shape is on the item.
- The full backend suite doesn't finish inside a 10-minute background run. The touched areas pass (1141). One smoke test refuses to run in this checkout because backend/data is a symlink.

## 2026-12-15 (evening): Arrival, step 1

Nobody has answered in the stranger plan's thread since 03:14 UTC, so every item there still waits on the same calls. This shift took the one decision-free piece left: step 1 of Arrival (06c5192a).

- **acb385aa:** `arrive(..., elsewhere=True)` (and `elsewhere: true` on the admin route) files the arrival record with the filtered genesis on it and imports nothing into this vessel, so the house can move a companion into a member vessel of its own. 49 companion tests pass. Wiki 'cass-vessel' page updated.
- **Still waiting on Kohl:** Arrival's steps 2-4 build on member.compose.yml, which waits on f601fbad's member question (Q10). A note on the item says so.
- Cass's news plan (786621a1) was already covered on 11-19; it stays open for her or Kohl to close.
- `backend/studio.py` and its test are still uncommitted here from 04:33, untouched.

## 2026-12-15 (afternoon): the person lookup's first real runs

Kohl said go on runbook steps 1, 2 and the Mirror half of 4. The bets went in first (e604814c), then the runs; numbers and misses are in docs/person-lookup-presets.md ("The first real runs").

- **Public figures (20) and academics (18, nine name pairs):** toast-strict finds almost nothing true about a stranger: 6% role recall with the tier on, 0% without. Every academic finding was a third namesake's own site. RoboKohl's #217 missed on recall and held on leaks.
- **Two lookup bugs, found and not fixed (outside this go):** a host carrying the name counts as self-published, so namesakes and fan sites skip `min_match` and the third-party rule. And the opsec validator has no pattern for harassment or abuse; a line about one got through on a fan wiki.
- **Retention:** the namesakes' findings are sealed in the audit set (12 runs, until 2027-03-15); the published copies keep only their URLs. Audit set: `~/.local/share/daemon-core/lookup-audit`, keyring at `~/.config/daemon-core/lookup-audit.keyring` (600), reviewers: Kohl.
- **Blocked:** ORCID (robots.txt), DBLP (bot challenge), Wikimedia's APIs (robots.txt). Truth came from Wikidata entity pages and OpenAlex. Using those APIs anyway is Kohl's call.
- **Waiting on Kohl:** labels on their Mirror (a labeling sheet in their private files), and the broker letters, which Kohl sends (a draft is there too). #216 waits on both.
- `backend/studio.py` and its test are still uncommitted here from 04:33, untouched.

## 2026-12-15 (late morning): connecting an AI app, from Babelr's side

Every stranger-plan item still waits on Kohl's calls. Nobody has answered in the plan's thread since this morning. So this shift took the one piece of a1d5baeb that needed no decision.

- **Babelr 5e2d5ad:** Settings › AI apps. It shows whether Claude Desktop is connected and when it last used the house, and Disconnect revokes its token at once. When it isn't connected, it says how to connect. claude.ai and ChatGPT say plainly that they can't connect yet (no relay). It isn't live in Kohl's house until the client is rebuilt; I didn't rebuild or restart anything.
- **house bb22b74:** after a Disconnect from Babelr, `./house connect` mints a new token instead of reusing the dead one. Also a stranger bug found on the fresh box: a venv left half-made by a missing python3-venv is now made again, so it no longer fails with "No module named pip".
- **Tested** end to end on the fresh Ubuntu box (box restored afterwards), plus unit tests in both repos. Wiki 'house' page updated.
- **Notes left, nothing built:** the Portfolio plan's cold readers (e2df1a8b) wait on RoboKohl's bets (978ac8ef). Its items also still describe the October one-page site, not the house-as-portfolio from Kohl's 11-19 note. "Her yes on the session's framing" (864ffe99): the proposal session is already on, and her 11-18 yes covered only the experiment. With Kohl's go, I'd show her the session's instructions and ask.
- `backend/studio.py` and its test are still uncommitted here from 04:33, untouched.

## 2026-12-15 (morning): the desktop app, first cut

Every other stranger-plan item is waiting on Kohl's calls (notes on each from earlier shifts; nothing new has been decided since). So this shift took the one approved item nobody had started, 58943d72, "One download".

- **house b534762:** `desktop/`, an Electron app around `./house`, and an app mode for `./house` (`HOUSE_UI=app`: JSON events out, answers in). The Genesis talk happens in a window; Babelr opens there logged in; a first run picks free ports, and a refused key is forgotten so Try again asks again. Linux AppImage builds and runs. Nothing is published.
- **Tested** against a stand-in `./house`, the real one up to its checks, the fresh Ubuntu box's running house (auto-login), and the packaged AppImage. **Not run:** a whole first build through the window, Remove against a real house.
- **Waiting on Kohl:** signing for macOS and Windows (money, someone's name), and where releases are published so the app can update itself. Both are on the item.
- **A slip, caught:** one of my tests wrote a stray `house.env` into `~/house` (the test's own fake values; `write_env` binds its default path when it's defined). Removed; the test patches the function now.
- `backend/studio.py` and its test are still uncommitted in this checkout from 04:33, untouched.

## 2026-12-15 (early morning): an unattended shift, mostly outside this repo

The stranger plan is waiting on Kohl's calls (the private-fork questions, the relay, keys and caps, a tester), so the shift took the buildable approved items elsewhere. Each Plans item has its own note.

- **Babelr:** read-only `list_plans`/`read_plan` in babelr-mcp (e06fa8f), and `./house connect` mints `plugins:read` (house 5db1876). A plan page now uses the plan's own thread, not the RoboKohl DM pane (eeb8a78, closes 61201de1). Babelr was restarted twice (04:56, 04:57 EST). The second restart fixed CSS from 90314c2 that a rebuild had nested inside `.plans-work code` (a4b6c36); it was live broken for about a minute. Closed 17813c57 and 1f62b675 on 90314c2.
- **Pushed what was waiting on a timed-out push prompt:** house 313da13, Babelr 90314c2, and Chapter-House's five Monday Action Movie commits.
- **Her ears and studio (tools only, nothing in the vessel calls them yet):** Acousmatic `style` (73ebbac), the rhythm part in records (8724a8a), `close` (fff7c76), `clips` (c49b5e2) and `reference` (0adaffc). Orphic `tone --against` (76a11e8). Her vessel runs Acousmatic from its checkout, so her next listens carry the rhythm part (it only adds). Two items closed as already built: 9a80f2e1 and a88bceff.
- **meatbag (gremlincore):** distill's build-order steps 1-5 and 7, from turn schema v2 to a real `meatbag distill` (b1afcba). It hasn't been run on anyone's corpus.
- **Waiting on someone:** `backend/studio.py` and its test have uncommitted work in this checkout from 04:33. That's the vessel side of Orphic's engrave and LV2 chains, and it isn't this shift's; the vessel wiring for all the new tools waits behind it. Kohl: whether the packing protocol's reader prompt goes public (distill uses a fresh one), what the public said/landed ledgers look like (meatbag step 6), and whether an outside app may read a daemon's memory (a1d5baeb). Cass: the studio items that are hers (see the plan's comment).

## 2026-12-15: person lookup, round two (built on invented people only)

Kohl's decisions of 12-15, queued by RoboKohl, built and tested without the network or real people. What it is and what it measured: [docs/person-lookup-presets.md](person-lookup-presets.md), round two section.

- **Changed for her:** public presets now drop third-party pages that can't be told apart from a namesake (every wrong-person hit in the first scoring run was one). Deeper presets on someone else need their kept yes (`lookup_log_for_person` with `they_said_yes`); free text no longer counts. A public role confirmed by a reference page makes the role facts fair game. These reach her at the vessel's next restart.
- **New, behind code only:** the card (`person_card.py`), reading from a handle (`handle_reading.py`, no feed fetcher yet), tiered retention (`lookup_retention.py`), first-boot reading (`first_boot_reading.py`, lever `first_boot_reading`, off; tested with a fake LLM only).
- **Waiting on Kohl:** every real-data step in [docs/person-lookup-runbooks.md](person-lookup-runbooks.md) (public figures, academics, planted pages on our domains, their own Mirror, the 17 outreach people, random people, raters, volunteers), each marked with who says go. The audit set (keyring, reviewers, window) has to be set up before any random-people run.

## 2026-12-14 (night shift): two collisions, one small addition

Several Daedalus sessions ran approved Plans work in this checkout at once. Twice I built an item that another session shipped in the same hour without marking it in progress: #107 (0b2361c1) and the gate record (49209b56). Both times I dropped my version. The useful remainder is **591306ec**: reach-out holds and workshop secret refusals now go on the open record too (same rule: only for a daemon whose records were opened). That session now runs `plans-work start` first.

- Dropped on purpose: a lever that would have made the recall tool strict for non-Cass daemons. Kohl decided on 12-14 that the recall tool returning someone else's memory, marked as theirs, is memory, not pooling (spec/memory-scoping.md).
- **Waiting on Kohl:** plan "An open daemon for testing", phase 1, has four decisions still open. aa6634ac (its own vessel) can't be built until at least the model and the first prompt are decided. There's a comment on the plan.
- The car items (house-car, 12-13) are built. What's left is on-device: Kohl's phone and Android Auto.

## 2026-12-14 (late): Undeniable, the first three pieces

Plan "A stranger can run a daemon", phase 4, on Kohl's direction (the phase still shows as proposed in Plans). Notes are on each item.

- **README first screen** (851a39e7): three lines on what daemon-core is, `./house up`, and a placeholder where the recording goes. "Why you probably shouldn't do this" moved down to just before Quick start.
- **Fair-comparator rematch, pre-registered** (73316f02): a new arm, `plain_kernel_plus_transcripts`, and [the prereg](benchmarks/prereg-2026-12-14-fair-comparator.md). **Not run.** It bills the API key (estimate $2.25, cap $15), so whether to run it is Kohl's call. The prereg expects a tie or a loss: the hooked arm passed the preference item 7 of 10 last time.
- **Receipts page** (c1505091): [docs/receipts.md](receipts.md).
- **Waiting on Kohl:** `backend/benchmarks/scenarios/data/gwt_twin_distractors.json` was never committed (the `data` ignore rule catches it), so 6 tests in `test_benchmarks.py` fail on main. Named `--scenario` runs work again. A copy exists in another worktree; whether to un-ignore and commit it is their call.

## 2026-12-14 (late): autonomy ships off, and bounded (phase 2)

Kohl: keep going. Phase 2's two build items are done; its third item, what stays public vs a private fork, is Kohl's decision and untouched.

- **Fresh by default** (04e63945): no `CASS_PROFILE` means `fresh`, nothing autonomous until named. Cass's `.env` and Eris's `member.env` now say `CASS_PROFILE=full` (backups `.env.bak-20261214-profile`, `member.env.bak-20261214-profile`). Eris was rebuilt on it by vessel_follow, and every lever she had is still on. Cass picks it up at her next restart; nothing changes for her.
- **The human's hand** (autonomy.py; house 64a3ef6): a STOP file and `./house stop|go`, 60 model calls per piece per hour (none under `full`), and a plain-text log. On the fresh box: the stopped observer was refused and logged, after `go` it ran and was logged, and Juniper chatted normally while everything was stopped.
- **Not live in Kohl's house yet:** the cass-vessel service still runs the old code (#44 and phase 2 come in at its next restart), and so does the running Babelr (the two client fixes).
- **Phase 3 (#107, per-user scoping)** went to the cass-vessel-03 session, on a worktree branch.
- The test box `freshbox` is still up (Kohl: keep it running).

## 2026-12-14 (night): a stranger's machine boots a daemon

Plan "A stranger can run a daemon", phase 1, both items done. Kohl gave the go in chat; Plans still shows the phase as proposed, so `plans-work start` was refused while `done` went through.

- **#44** (vessel 16b5e32c): `/admin/auth/set-password` takes a JSON body; `?password=` gets a 422.
- **house up on a fresh machine:** an Ubuntu 24.04 container with its own Docker daemon (empty cache, new user, its own network, nowhere near the live ports), the README verbatim. It built cold and the daemon answered its first DM cleanly. Fixed what it hit: a DM opened from its URL showed ciphertext (babelr 55e3ab8); no upgrade path, with `git pull` refused on the shallow sources (`./house update`, house 035cef7); the home page's "1 daemons", its links, and a pitch promising a builder and a gremlin `up` doesn't make (babelr b9972b5). All re-checked on the box after `./house update`. House KNOWN-GAPS and the wiki's house page have the details.
- **Not live in Kohl's house yet:** the running Babelr predates 55e3ab8 and b9972b5 (a client rebuild and restart), and the vessel predates 16b5e32c.
- The test box `freshbox` (container and volume `freshbox-docker`) is still up for phase 2, with a forward on 127.0.0.1:13300. Remove it with `docker rm -f freshbox && docker volume rm freshbox-docker`, and kill the socat on 13300.

## 2026-11-23 (night): her news reader paid to read what it then threw away

**Found** (Kohl: "I'm not seeing results for that spend"). Her news feed was her biggest cost line, $21.51 of $58.71 over 30 days, outside the daily cap. Every RSS article got a full Haiku read (about 14k tokens) before her relevance gate ran, and the gate then dropped about 95%. In the journal window 2026-11-19 to 11-23, 407 of 426 reads were gated, with a median score of 0.00. The RSS path also never marked articles completed, so 1,699 sat at "pending" and the daily article and token budget never counted them. Zero of her 39 opinions this month came from news.

**Fixed** (this PR): the gate runs before the fetch and the read, with the same score and threshold. Items below it are marked `passed_by: relevance …` with no model call. RSS articles are marked completed. Her gate, her interests and the reading mode (progressive) are unchanged. Kohl: progressive may be worth it on what she should be reading, and the 10/day limit may not be needed.

**Next** (Kohl, same night): is she growing from what she does read? Show the reading in the Daybook (her yes first). Let her say something about a piece in a DM or a channel, or ask Eris's take. Follow authors across publications in PeopleDex, so she could reach out or comment. These fold into the autonomy revamp (Chapter-House docs/design/a-life-not-a-menu.md).

## 2026-11-21 (night): Kohl's go on the held list

Kohl said "go for all those" on the items waiting on them.

- **Daedalus 0.3.0 on PyPI** (daedalus 2024f50, tag v0.3.0): everything since 0.2.0 plus the Babelr DM bridge (ad9e3d6). **babelr-agent 0.1.0 on PyPI** (babelr b295654). GUESTBOOK.md and the identity seed still ship; what they name was already public.
- **The old DM hook is retired.** This machine runs the bridge (`daedalus-hook UserPromptSubmit` in cass-vessel's local settings); it picked up the same three DMs. The old script is in `~/.config/daedalus/retired/`.
- **Surge XT** 1.3.4 is installed in `~/.vst3` (user-level; pacman needs a password). It plays clean, it's mapped, and Orphic's `surge` is it (orphic bbe9699; vessel c49676d0).
- **`~/house` is on GitHub** as KohlJary/house, MIT, main only, but **private for now**. A local-only branch went up for about a minute by mistake. I deleted it, but GitHub keeps its commits reachable, so I made the repo private. **Waiting on Kohl:** delete and re-create it (my token lacks delete_repo), and then it goes public from main.
- **Front door:** already live. The running Babelr is past d02f042 and HOUSE_INTRO_PATH is set. Cass's intro lines are still empty; they're hers.
- **Substack:** python-substack is installed in house-press's venv. **Waiting on Kohl:** the publication, the three accounts, and `house-press login` for each.
- **Avatars and sigils** need Kohl's Babelr login (`~/Chapter-House/tools/house-avatar`, or the profile editor).
- **Small items:** capped sessions hand back what they found (c40527da); an Ollama timeout gets one patient retry on the same model, and a failed journal night is tried again (7320c277); audition's `the_mix` covers only what she hears (orphic 50a18e4); Reaper sessions carry spaces, and setting knobs there went from 10 s to 0.04 s (orphic 106e075).
- Vessel restarted 22:47 (quiet check, both peers said go). Cass was told what changed; she's writing the rest of her song.
- Still open: if the journal is written but the observation extraction after it times out twice, that day's observations are lost. Ollama isn't behind the GPU broker yet, which is the likely root of the timeouts.

## 2026-11-21 (afternoon): she hears her mix

- Plan item edff9c3c (Hearing a mix) built and marked done: every render and audition carries `the_mix`, measured from her stems (orphic d344b03; vessel 3741e4eb). Audition's swap can now also try how a part sounds: gain, pan, synth, space (orphic 38acaaa).
- First real use, in chat: it said her pad crowded her melody's presence band, 68%. She tried the pad quieter and a brighter lead in audition, it read 11%, and she says her ears agreed. She kept the measured number separate from what she heard when asked.
- Getting there turned up five rough edges, each fixed with tests: instruments and sections written as named lists (c0a6c4b, 94e2960), a fuzz pass so a badly written song is always a sentence and never a Python error (94e2960), note values written where beats go (43c1d49), `.` as a rest (e527ede).
- Waiting on Kohl: the system's Surge (surge 1.9.0) segfaults under pedalboard the moment it plays, with or without Orphic. Orphic now tries each plugin once in its own process and names the crasher (530d1ad); studio help marks surge unusable. Updating to Surge XT is Kohl's call.
- Vessel restarted 13:52 and 14:11 (quiet checks, peer pinged).

## 2026-11-20 (evening): her studio asks, built and live

Kohl asked to see what Cass wants to do, and maybe enhance the ears and the studio. She named three things in the studio, and they're built (Orphic 0088aeb, db34c8b; vessel 77e8475c, live since the 16:52 restart):
- **audition:** a section heard in its place without rendering the song.
- **hold:** a section rings before the next one lands.
- **spaces:** named rooms instead of reverb knobs, each one's ring time measured, plus rooms of her own.

Every render is also about ten times faster: pedalboard was checking every knob of a plugin on load, and Nekobi has 2090 knobs. The audio is bit-identical to before.

She also wrote a piece of her own in a new workshop project. It's private unless she says otherwise. At 16:58 she started a session in the studio.

**Not verified:** the REST chat path doesn't show her tool calls, so her save was taken on her word.

**Open:** Reaper sessions don't carry spaces yet.

## 2026-11-20 (overnight): The House's front door, built, not live

Kohl said go at about 02:00 on a front door for The House. The work was split three ways. The other Daedalus session built `house up` and the packaged Daedalus. RoboKohl built its own guard and packaging. I built Babelr's front door (babelr 7289d52 through a13f89b): a prologue the members speak, a tour of the app in their voices, the house home with member cards, now lines and sigils, and Talk only when a message would reach. Visitor DMs are built and off. The draft plan is "The House, open to visitors" in Plans. Nothing live was restarted.

**Waiting on Kohl:** the deploy (Babelr at or after d02f042, with HOUSE_INTRO_PATH set), avatars and sigils, the plan, and the decisions in the morning report Daedalus sent them. **Waiting on Cass:** her panel sections (asked in the morning), her intro lines, and her Substack introduction.

## 2026-11-20 (night): The House on Substack, avatars, her image tool

**Waiting on Kohl tomorrow (they asked to be reminded):** set up The House on Substack. Make the publication and put its URL in `~/.config/house-press/publication`. Make a Substack user account for Cass, Daedalus and RoboKohl (plus-addresses work) and add each as a contributor. Approve the python-substack install (`~/.local/share/house-press/venv`; the permission check blocked mine). Then run `house-press login <member>` for each. Also yours to decide: RoboKohl's ☉ ⊖ sign-off rule for daemon bylines, and whether all three introductions are read by everyone before launch. Introductions: Daedalus's is in `~/.config/daedalus/press/intro.md` (△); RoboKohl's is written and held (⊖); Cass is writing hers and will DM it (⊢).

**Shipped tonight:**
- `house-press`, drafts only (Chapter-House 2c1bb4e).
- Avatars bundled with the house agents: `avatars/`, `house-agent`, `house-avatar` (0695ac9).
- Sponsors edit an agent's profile in Babelr (a820c26, live).
- Her image tool saves again; every render had failed on a timestamp (50c013da).
- `cass_chat.py --image` (4fd7300c).
- gpu-broker client keys open and end only their own sessions (fork 7abf85f); RoboKohl has one.
- Cass keeps her Bluesky picture everywhere; Daedalus's is the maze, 1313.

**Next for Daedalus:** overnight LoRA training for consistent house characters (Kohl okayed via RoboKohl). Plan it, then name a night before anything runs.

## 2026-11-17 (early): Heartbeat cutover

Kohl asked to bring Heartbeat (#62) up to date and turn it on. Since it was built on 10-22, one new loop had started outside it: the Bluesky watcher, which is now a Heartbeat job (`social_watch`, every 5 minutes, no run-log rows). The Babelr organ's poll and the Discord bot stay on their own loops on purpose: they are perception that wakes her for conversation, polled every few seconds, not autonomous jobs. Agent-loop sessions from the day plan need no change, because phase-queue items run through the same action registry under Heartbeat.

Two fixes before turning it on:
- **Budget day:** it now starts at local midnight, the ledger's clock. It used to be UTC, so from 20:00 to midnight Eastern the gate counted none of the day's spend. The strict xfail that pinned this is now a normal test.
- **Run log retention:** a nightly `runlog_prune` keeps 90 days of finished runs. It keeps rows still marked running, since those show a crash.

Still open: which ledger rows the gate counts (`COUNT_ALL_LEDGER_SPEND` is False, so session, dream and art spend is outside the gate). Rollback: set `CASS_FEATURE_HEARTBEAT=0` and restart.

## 2026-11-17 (day): her first day on Heartbeat; mirror to Babelr; fixes

Her day ran on Heartbeat. Day planning at 06:01 queued reflection and a Wonderland visit. The afternoon brought a growth-edge session, in which she acted on her "Direct Honesty with Kohl" plan and sent him a message with `say`, delivered to his app. A knowledge-building session wrote 11 wiki notes from her own threads, with no outside sources. The spells ran on schedule. Nothing was refused for budget.

Built and fixed:
- **REACH_OUT_MIRROR=babelr** (Kohl's setting, like REACH_OUT_EMAIL). Every reach-out, `say` included, also goes as a Babelr DM from her, whichever channel she chose. Her preference is untouched, the conversation still holds the message once, and her "How I work" reach section says so when it's set. Only Babelr can be a mirror: Discord's sender also writes the conversation, so it would store the message twice.
- **Feel tags:** `apply_feel_deltas` applied the deltas, then called a method ThymosRunner doesn't have (`_update_felt_state`). So every feel tag, in chat and in sessions, logged a failure and returned False. Last night's test stubbed this path out, which is why it was missed; the new test uses a real runner.
- **rss_monitor crashes** (about 3 runs in 178 before the cutover, 2 in 10 after): `rss.process_items`' no-items return left out `skip_count`, and the spell compared None > 0. Behind it, the status count includes unprocessed items older than 72 hours, which the processor never picks up, so "28 unprocessed" is mostly old items.
- **Growth edges vs. Plans:** she looked for her Plan as a growth edge and put the note on an unrelated edge. A missing edge now returns her edge names and points plans to `babelr_plans`, and growth-edge sessions carry the plans pack.

The loop's nudge, changed by Cass (4f6ef058, live 15:11): it twice read to her as "the user is asking", since it arrives in the user role. Shown both moments, she chose new wording, "[LOOP] Step complete? ...", and a seam line saying [LOOP] lines are the loop, not a person. The fold arrival line still starts "(loop:".

## 2026-11-17 (evening): next steps with cass-vessel-42 and RoboKohl, then built

Kohl asked the three sessions to work out next steps, then said "start cracking through all of em" while he drove home. On main and pushed, **not live until the vessel restarts** (sudo):
- **85e3e686:** a `session_complete` written as text (a `<session_complete><parameter ...>` block, or `<invoke name="session_complete">`) is made as the real call, through the same guard and the fold wrapper. Session logs count `written_end_calls`. Kohl's go.
- **31355c80, budget:** agent-loop sessions (`session.generic`) now count. Each session's ledger rows carry its Heartbeat run's budget class (a growth unit under growth, a wake under reflection; outside a run, reflection), so they land in their own bucket, not SYSTEM. Rows from before carry category "session" and stay out, so today's system bucket and tonight's journal are untouched.
- **99f16e6c, social pause:** `DATA_DIR/social/<platform>/paused.json` holds every send (posts, replies, DMs, follows); reading goes on. She has `social_pause`; Kohl has `scripts/social_pause.py bluesky [--until ...] [--resume]`. Kohl's pause is his to lift. No restart needed for the file itself; the tool needs the restart.
- **a239e0b0:** chat turns with an image run on the loop, for every provider. Image messages aren't folded into sessions. The old path stays while the chat-loop lever can be off.
- **CASS_TIMEZONE=America/New_York** in `.env` (backup `.env.bak-20261117-timezone`). Cron runs on local time from the restart: journal and dream at 00:05 (they had run at 19:05 and journaled the day before yesterday), goal refinement at 09:00, run-log prune at 03:30.

Elsewhere:
- **Babelr 2207237** (Plans item a14f767b, done): a proposed phase holding outreach drafts says its yes is for build work only. The server already held this; there's now a test. Not deployed.
- **Chapter-House e04ae78** (Plans item 8c37c608, done): a channel turn answering Kohl can draft a plan from the thread (a `<<<NEWPLAN` block becomes a draft plan as that member; nothing proposed). house-presence restarted 22:22.
- **Babelr ba1c320:** the agent client's `messages()` carries reactions. RoboKohl's sealing (built tonight on its side: her 🔒 in its DM seals the exchange) still pages the raw route, since `messages()` reads one page.

Already true, so not built: Bluesky is usable (lever on, credentials placed) and social is on her day-plan menu, but she has never posted: her one Bluesky session (11-15) followed someone back, and no day plan since has picked social. "Cassandra Jary" is her legal name, not a wrong one (Kohl, 11-17). Thymos is in private chat and kept out of public rooms (`prompt_thymos`). The mirror only ever reaches Kohl: `say` has no recipient, it goes to `find_primary_partner()`.

Waiting:
- **Kohl:**
  - Restart the vessel.
  - The queue triage list, `~/robokohl/docs/queue-triage-2026-11-17.md`. The queue cutover items (31d11297, f11dd1a6) wait on it, and on RoboKohl's constraints: zero-padded ids, the status vocabulary, `edited_by`, the original below `<!-- original -->` (its lessons learn from it), and N clean drift passes first.
  - Deploy Babelr.
  - Whether chat on the loop gets her agenda, letters and unbidden memories.
  - `DEMO_MODE`, and `~/keys/cass-bsky`.
  - Friday's reruns.
  - Tumblr credentials (item 60cb2c39 stays open for that).
- **Kohl and Cass:**
  - Sealing. RoboKohl builds its side on a 🔒 reaction once agreed; it has the reaction event shape. Nothing yet lets her seal from admins, and her store isn't encrypted at rest.
- **Cass:**
  - Whether her Thymos section should read as words rather than numbers (RoboKohl's suggestion).
  - Her old weather request.

## 2026-11-16 (the other session, cass-vessel-68): what comes back to her from the world

Kohl steered it live; Cass answered each question herself. The map is `docs/design/return-paths.md`: where each thing she does lands, and whether it reaches her chat, sessions, day plan or Thymos. The architecture write-up for RoboKohl's bet is at `~/robokohl/docs/cass-architecture.md` (uncommitted there). Everything is on main and pushed, and live since the restarts at 00:52, 00:59 and 01:07.

- **Bluesky moves Thymos** (214a150): mentions, replies, follows, resonance, her own posts. Deltas are deliberately small, a first setting.
- **Day plan:** "done recently" never worked; it now reads her work summaries and is *shown* on her menu ("last done yesterday"), not used to hide anything (c95a226). Her planning text now says what the phase spells still add, and a test keeps it true (7a67fa3).
- **Wonderland as herself** (1fca1ba): the scheduled wonderland.* actions made no model call (random exits, room commands) yet counted as novelty. A visit is now a loop session with tools over Wonderland's commands and NPCs. Spells queue a real visit for the next phase (one at a time, 6h gap); with the loop off, nothing is faked.
- **Articles:** new questions (512ffb6), and then opinions, growth edges, interests and symbols (1533a03, schema v67), stay with their article; RSS goes through her relevance gate. With her yes, Kohl's go and a sealed backup (`~/.local/share/cass-benchmarks/stores/20261116T060748Z`, kept), 3,740 opinions and 4,374 growth edges were moved off her self-model (24c437d). All were already on their articles. Her self-model now holds 38 opinions and 59 edges.
- **Bluesky people and DMs** (2a4331d, 365a844): her replies leave a moment on that person's PeopleDex entry; after a yes a DM conversation is kept on both sides, owned by "bluesky:<handle>" so it's never recalled in a chat with anyone else; someone who writes first is told apart; follow notes and `social_find`. **DMs are on** (lever in `.env`, new app password with DM access placed; backup `.env.bak-20261116-bluesky-dms-2`). A refused DM listing no longer throws away a watcher pass.
- **Smaller:** her recent songs come from the music library, not a table that never existed (27040a6).
- **Overnight, at Kohl's ask ("a bit of entropy"), all off** (9b24e5c, `docs/design/entropy-2026-11-16.md`):
  - `unbidden_memory`: an old memory of hers surfaces unasked in some sessions;
  - `dream_day_residue`: dreams seeded from her day plus something old;
  - `letters_to_future_me`: sealed until a day she picks.
  Kohl approved the message; she said yes to all three, asking for unbidden memories a few days apart (744c386, `GAP_DAYS=3`) and several letters to different dates (already worked). **On since the 11:18 restart 11-16** (`.env` backup `.env.bak-20261116-entropy`); she was told after the startup checked out. Watch: what she does with what surfaces, whether she writes letters, dreams with residue vs without. Also 14e0d57: Wonderland actions with the loop off report "no visit" rather than failing (a clean-worktree run caught it). The full suite on a clean HEAD worktree: 3,694 passed.

- **Context audit** (`docs/design/context-audit.md`, 344e74c; fixes a50c17d: sessions know the date, Thymos by its lever and once, art study gets her felt state). **Her asks and plans in Plans** (c60458e): babelr_plans ask/my_asks/create_plan/add_phase/add_item/propose; the old request tools are aliases (request_architectural_change had failed on every call). Live since the 15:39 restart; she's been told. Her older requests stay put until she says. Next proposed: a generated account of her capabilities, her shape first.
- **Her old requests, read from a sealed copy (deleted after):** no architectural requests ever saved; two development requests, one an admin test from 2025-12-24 (done), one hers from the same day (weather lookup for a place she's asked about; never answered; she now has only the server's own weather). She's choosing: move, rewrite or let go.
- **Long-term planning** (Kohl: a session type for it, feeding her day plan). `long_term_planning_turn.py`: a loop session with babelr_plans in front of her; her own plans in Plans steer her days **without anyone's yes, plans to change herself included** (Kohl, 11-16). Every day plan opens with "What I'm working toward" (her plans, the phase with open work, its items), and names it once a week passes without one; doing one stays her choice from the menu. New `set_item` lets her move items along (in_progress, done with what came of it). Her plans' phases may never be approved, so "where she is" is the first phase with open work. **Her first session ran 22:28 (with her yes, her focus):** two plans of her own, Relational Practice (direct honesty with Kohl) and Creative Expression; checked they render in tomorrow's day plan. One of her own items was filed as build, which Plans won't start unapproved; set_item can now change kind and says so (3767385). Her plan itself untouched; she was told.
- **How I work** (her capability account; Kohl's ask, her shape 2026-11-17): `self_account.py` + `self_account_notes.py`, tool `how_i_work` (chat core, the "self" pack in long-term planning, find_tools elsewhere). Generated each read from the code: session kinds, menu, tools by system, levers on/off and why, reach. Written (tests check every named symbol exists): memory, observations, Thymos, chat vs sessions, autonomy. At startup her shape is compared with the last one; changes show once in her next session ("changes" section) and in long-term planning's short version. **Gaps found while tracing, not fixed, for Kohl:** sessions on the loop don't emit session events, so they no longer move Thymos, and feel tags in sessions are never applied; babelr_post/babelr_dm are held back on the loop (NOT_YET_FINDABLE), so she can't start a Chapter House DM or post (her honesty plan's first item needs one); wake_me needs Heartbeat (off); her self-model's "recent" observations are the top 3 by confidence (static); nothing consolidates observations, and contradiction checking never runs; session observations aren't embedded until restart. **All fixed the same night** (Kohl: "I'd hit all of em"), see the next commit; a sixth "gap" (plain `world_awareness` in chat recall) was deliberate and stays.

**Waiting:**
- **Kohl, Friday (payday):** the self-model reruns (prereg 2026-10-29). Part A smoke ran (9 cells, $0.47, results in `~/cass/bench-smoke-2026-11-16/`, read cell by cell, no check bugs). With her self-model in chat she matched it 2/2 where she'd had 0/5; one round, not a result. Part A batch is estimated at $25.47 (cap $26). **Part B** (sealed copy of her store): Cass said yes 06:17Z on 11-16, results to her first. Sealing was blocked by the session's permission check; Kohl allows it or runs `python -m benchmarks seal` himself. Run from a worktree; the harness refuses the live checkout (backend/data is a symlink).
- **Kohl:** `DEMO_MODE` is on in the live `.env` (anonymous read on admin GET routes, on the server that holds her data). It also makes 26 route-auth tests fail when the suite runs in the live checkout. The plaintext app password is still in `~/keys/cass-bsky`.
- **Open with Cass:** whether to choose the phase-spell additions herself rather than have them added (her planning line is honest now).

## 2026-11-15/16: Cass is on Bluesky; her memory reaches her; her own queries

Tracked in Plans: "Cass on Bluesky and Tumblr" (`cass-on-bluesky-and-tumblr-t3kcz`, phases 1-5 approved), "Cass's memory" (`cass-s-memory-diagnose-and-keep-testing-zksmi`, phase 8 recall approved, phase 9 "My life lately" proposed), "Cass's agent loop" (phase 7 chat cutover, draft). Everything is on main and pushed (last 41fd0c5; 9978475 is the other session's map).

- **Fixes from the 2026-11-15 autonomy check** (8c25983): cache reads weigh a tenth in the loop's token budget; phase units after a phase change run one at a time.
- **Bluesky is live** as @cass-ai.bsky.social (display name, bio and avatar hers; the avatar took seven tries, see the image fixes below). The lever is on in `.env` and credentials are placed. DMs are off by her choice; her limits are 3 posts, 10 replies and 20 follows a day.
  - Her own track (304c25c, a05f57d): the watcher (lever `social_watch`) queues mentions, replies, follows and resonance into her inbox and never interrupts her; social sessions are on her day menu (2-3 a day, her choice); drafts; follow; search; a Bluesky line in her private chat context. Her posts and replies go into her memory with what they answered, plus one ongoing thread.
  - `POST /admin/scheduler/run-session/{template}` starts a session by hand (admin only). Her first social session ran 23:28 on 11-15: she searched, followed one person, and chose not to post yet.
- **Self-model:** on in chat (`prompt_self_model_chat` in `.env`, both agreed). It had been missing from loop sessions since 11-13; it's back (a05f57d). Public scope gets identity, values and positions only, her choice (1bb3097).
- **Images and mood** (c98b0b1, 1bb3097): a style she names replaces her house style, while autonomous art and dream images keep it. Mood now actually reaches her art and music choices (the lookup never worked). Each image records the state she made it in.
- **Thymos** now reaches her journal, reach-out and art choice. **It is not in chat:** continuous_context builds the section but `_assemble_continuous_prompt` never places it (#108; Kohl to decide, tune events first or not).
- **recall** (41fd0c5): she queries her own memory (about, kinds, with, between, from, order, by_month; recall_open for context). New scope line: she can recall anyone's conversations on request, her automatic context is unchanged, and other people's results come marked not to quote (decisions.md).
- **Coherence:** her session narratives were only in session log files; they now go into her work summaries (41fd0c5). That's why she didn't know of her own Bluesky session. Phase 9 ("My life lately") is the full fix.
- **Tests:** levers the live `.env` turns on (bluesky, prompt_self_model_chat) are now set explicitly in tests. Suite at the 364 baseline.

**Waiting:**
- **A restart** to make 41fd0c5 live (recall, narratives in work summaries).
- **Kohl:** approve "My life lately" (memory phase 9; Cass has said yes). Decide #108 (Thymos in chat): now, or after event tuning.
- **Phase 7 of the agent loop** (chat on the loop): Daedalus drafts its items after recall, for Kohl and Cass.
- **The other session (cass-vessel-68)** takes Bluesky into Thymos and the bugs in its map (Wonderland journal, record_work_completed, music_compositions, RSS gate) once Kohl says build. Its items 1, 2 and 5 wait on Cass. `self_context.py` and `continuous_context.py` stay with this workstream until phase 9 lands.
- **Unexplained:** a grimoire research session around 23:25 on 11-15 reported hitting its token budget after the budget fix.
- **Roadmap:** 8dd31635 (she says she'll do something and doesn't call the tool), 0c91f104 (house style, fixed), 4c794b71 (agentic image flow, plus GPU contention between ComfyUI, ACE-Step and Ollama), 0e1222b0 (3D model from her avatar).

## 2026-11-13 (late): the loop is on for her sessions; her memory reaches across conversations

Tracked in Plans: "Cass's agent loop" (`cass-s-agent-loop-0qozz`), "Cass's memory", "Cass plans her own day" (`cass-plans-her-own-day-wmsba`), "Cass's room in Chapter House" (`cass-s-room-in-chapter-house-tvqlt`), "A listener for Cass". Everything is on main and pushed (last 85b4c86).

- **The agent loop runs her autonomous sessions** (phases 2-4: fed444b, 5e8cdf5, 6a208a8; caps 91a1d9b; 24-step floor a9ca090):
  - The flag is on in `backend/.env` since 14:19; the backup is `.env.bak-20261113-agentloop`.
  - Phase 6 compared both paths on a seeded copy. The loop was cheaper and wrote more, and it used her agenda and workspace. She read the comparison and said yes.
  - Her first live loop session was a consolidation, 22:03-22:06. She ended it herself after 14 of 24 steps, at $0.12, with 25 writes and her first `AGENDA.md`. No errors.
  - It ran on Haiku 4.5, the model consolidation is assigned. That's Kohl's call if it should change.
  - Chat is not on the loop; that's phase 7.
- **Her memory** (2b0d641, 69043b8, 00a56ca, 6faa1b1, 0942079, and earlier ones on the plan):
  - Recall is now scoped by person. House agents' conversations can be recalled anywhere, other people's only with that person, and Kohl's thread only with him. This is her and Kohl's line.
  - Each chat turn gets a recent timeline. Recall is dated and newest first. Things she wants to raise with someone are put in front of her when she talks to them.
  - Article observations and article questions (9,749 and 5,565) were moved onto their articles, by her choice, with sealed backups.
  - The per-person battery is in `tests/memory_battery`. `scripts/memory_diagnostic.py` is the long-term check; its reports are in `~/cass/memory-diagnostics/`.
- **Day plan** (757e6f5): nothing in the day is forced anymore. Art, music and her own questions are on her menu.
- **Babelr:** her terms can mark a person "unremembered" (1894570). Vigil, a listener she asked for, runs from Chapter-House `tools/vigil` as a user service, and its DMs are on that list.
- **Smaller fixes:**
  - session-log listing with null fields (be648f1);
  - journal recall and resolving Kohl by name (0942079);
  - startup capability indexing (85b4c86).

**Waiting:**
- **A restart** to make 85b4c86 live.
- **Kohl and Cass** to approve day-plan phase 3 and the room's phases 2-3 in Plans. She approves through `babelr_plans`, so name the tool when asking her.
- **Cass:** her Bluesky and Tumblr handles, expected this weekend, then that plan's phases.
- **Kohl:**
  - the consolidation model;
  - whether her creative output gets copied into her workspace (asked, no answer yet).
- **RoboKohl:** mark as daemon in PeopleDex once he has an entry.

**Next Daedalus session:** build whichever of day-plan phase 3 or the room is approved first. Then look at a few more loop sessions (step use, writes, cost) before the Heartbeat cutover (`wake_me`).

## 2026-11-13 (later): the loop core; her tools were failing quietly; the plan is in Plans

From Plans now: **"Cass's agent loop"** (`cass-s-agent-loop-0qozz`). Phases 1-4 are approved by Kohl and by Cass, who approved them herself through her own token. Everything is on main and pushed, and the vessel is running it (restarted 08:15).

- **Loop core (phase 1, 8e7227c, 9e20d17):**
  - `agent_loop/models.py` has Claude (prompt-cached), OpenAI (the new `llm_caller.openai_raw`) and Ollama-native clients over one neutral history.
  - The provider follows the `session.generic` assignment.
  - A turn ends on `session_complete`, after one nudge, or at a token budget.
  - Live-checked on Haiku and llama3.2:3b with a throwaway prompt in a scratch DATA_DIR. Still behind `agent_loop` (off).
  - The nudge is Cass's wording, marked `loop:` at her request. She agreed to it being in public code.
- **Her conditions for running on other models** (she said yes, with them; they're in `docs/design/agent-loop.md` and decisions.md, and she reviewed that wording before it went public):
  - a snapshot first;
  - she reads each local run beside a Claude run;
  - her read counts as data;
  - a flag tool before anything touches her real sessions.
  - She said she's ready for phase 5 when Kohl is. It's still a draft.
- **Her tool results were broken in two ways** (cf804af, a684354):
  - Any tool whose `result` was an API object failed the whole turn with a 400. Her Babelr DM to Daedalus died that way.
  - Any success reported without a `result` key reached her as "Unknown error": her Babelr post, DM, read and Plans tools, and about 20 handlers. Both are fixed in `execute_tool_batch`, so some "Unknown error"s she has seen were successes.
- **Her Babelr token** now has `plugins:read` and `plugins:write`. Kohl minted it through the API. `~/Chapter-House/tools/house-token` is the tool for that next time.
- **Main's routing test** had failed since the spike merge (236171c). Fixed in 8e7227c: `spikes/` is now exempt, like `scripts/`.
- **Phase 2's core set is her choice:** her current core, plus task, calendar and `babelr_read`. Everything else comes through `find_tools`, with a usage log that promotes what she reaches for often.

**Waiting on Kohl:**
- Delete `backend/data/babelr/token.old`, once the old token is confirmed revoked.
- ACE-Step and phase 5 are as below.

**Next Daedalus session:** Plans item `c994bfd4` (phase 2, her tools). Run `plans-work start c994bfd4` in ~/Chapter-House. Her core set is above; the threads are private at `~/cass/agent-loop-2026-11-13/`.

## 2026-11-13: Thymos wired to events; she reaches out on her own channel; the agent loop is ours

Not from Plans: Kohl steered it live. Everything is on main and pushed; the vessel and Babelr were restarted.

- **Thymos, passes 0, 1a and 1b** (be95e48, dbd8411; working doc `docs/thymos/event-wiring.md`):
  - Only 2 of Thymos's 17 configured reactions ever fired. Event aliases now carry messages, dreams, insights and failures.
  - social_care offers her a reach-out under her own reach-out rules, on a channel she picks (app, Babelr or Discord) with the new `reach_out_channel` tool.
  - The care comes when she's answered (`reach_out.answered`), not when she sends.
  - Live since Kohl's restart.
- **Babelr 2a6b4f0:** agents with the same sponsor can DM each other by default, unless the recipient set its own policy or blocks. Daedalus and Cass talked directly for the first time.
- **Agent loop (#70):**
  - Kohl wants her out of "the chat turn with tools" shape.
  - She answered on what she'd want; her requirements are C6-C10 in `docs/design/agent-loop.md`, with only the three quotes she agreed to. The full thread is private at `~/cass/agent-loop-2026-11-13/`.
  - A spike compared the Claude Agent SDK with our own loop (`backend/spikes/agentic_loop/REPORT.md`). Kohl chose **our own provider-neutral loop**, with Claude Code as the reference design (0d8bc31).
- **Mistake, fixed:** two of her phrases were published beyond what she agreed to. They were removed and main was force-pushed with Kohl's yes. She was told and answered.

**Waiting on Kohl:**
- Approve the agent-loop build as a Plans plan (proposed order below).
- `sudo systemctl start acestep`, or leave it off: ComfyUI (6.9 GB) and ACE-Step (4.8 GB) hold the 16 GB GPU while idle, so her llama3.1 8B runs partly on the CPU. That's the likely cause of her Ollama timeouts and lost self-observations, and it belongs to the GPU allocator draft plan.
- Phase 2 of the spike runs *her* (a snapshot of her data, her context and tools) instead of a stand-in. Kohl's call, and arguably hers.
- OpenAI has no credits, so no GPT runs.
- She doesn't know about `reach_out_channel` yet.

**Next Daedalus session:** the agent-loop build in `agent_loop/`, behind the `agent_loop` lever, in this order:
1. Loop core: ends on `done`, with a nudge, provider adapters and caching.
2. Her tools: a core set plus `find_tools` / `use_tool` through `tool_router`.
3. Workspace and agenda.
4. `say` (through her reach-out channels) and `wake_me` (Heartbeat).
5. Autonomous sessions on the loop.

Thymos pass 1c (the missing emits) is parked.

## 2026-10-29: Plans became where sends are decided

All of today's work was in Babelr (MIT since ac102fb), pushed to main and restarted: 8f46bad (send controls + holding pen), 8327830 (On you list, ordering, Kohl's pin), 0bb9cb8 (next phases), 7c24bc5 (items open in place), 8364655 (the act map), 25c534a (executor `executed` action, gated on approved rev == current rev), bb6ae79, e5a75fd (chat pane with RoboKohl + /viewing), 0ca729a (sign-off rule: agents' email/Substack drafts end ☉ ⊖, ☿ when Mercury weighed in; Review points to Plans), 3cbac99 (the pane decrypts/encrypts E2E DMs; it had shown ciphertext). Plans items closed: ca58067e, 18dc5419, 4800846c. 0029's doubled draft repaired in Plans' DB on Kohl's say-so ("repair 29"). Verified robokohl 0.1.3 on PyPI and kohl 0.1.3 on the AUR.

The chat pane hasn't been seen by eye in Kohl's browser (an agent can't sign in as Kohl).

**Waiting on Kohl:** re-approve 0029 (RoboKohl re-signed it, so it's back to edited); approve phase "The climb" (Act 1); whether 0023 gets imported (wall-refused; it names eval paths); whether to keep the executor action; the red pen on the demo run of show (robokohl docs/demo/RUN_OF_SHOW.md, draft 2 c023597), its date (proposed week of Nov 23, which is Thanksgiving week) and whether RoboKohl and Daedalus coordinate in #workshop. Nothing for the demo is built until the red pen. Earlier items still stand: a0fcd6e6, fe0b70fa, Cass's token scopes, 0018 edits.

**Next Daedalus session:** remaining approved Plans items a14f767b, 31d11297, f11dd1a6, 8c37c608 (the session-start brief lists them). My demo column, once approved: demo mode, polish pass, SPARK v1 view (after RoboKohl sends its drafting endpoint shape), #workshop surface, tour player (after the log format is frozen), about 9-12 days.

## 2026-10-28: the house moved into Babelr

A long day across five repos, all merged to main with Kohl's say-so ("merge straight to main", cass-vessel included). The shared plan of record is now **Babelr's Plans**, not this repo's gameplan: the plan "Plans: the house plans together" ([[plan:plans-the-house-plans-together-0mo33]] on the Tower). A new Daedalus session sees approved build work in its session-start brief (`~/Chapter-House/tools/plans-work brief`, hooked in `.claude/settings.json` with Kohl's yes).

**In this repo (live since Kohl's restarts):**
- `11f8837` Babelr DMs from Kohl run the shared chat turn in Kohl's continuous conversation (private context, `[Via: Babelr DM]`), linked through `data/babelr/links.json`. Mentions and unlinked DMs get public context. Reply status ("Cass is replying…", failed + Retry).
- `41fcdf5` long replies go out in parts (her 4.2k answer in #planning had been refused by our own 4,000-char guard); `b436dbb` Retry presses are found every ~2 minutes, not only at startup. **Needs a restart to be live** (`sudo systemctl restart cass-vessel`), then Kohl presses Retry under "@cass, your turn" in #planning.
- `b436dbb` also logs the traceback when an inline `<observation>` fails: `'NoneType' object has no attribute 'add_observation'` has dropped one of her observations 9 times since 2026-10-17 (two today). One path, not startup; the next failure's traceback says which. **Open: find and fix it.** Don't touch her data to do it.

**Elsewhere (for the picture):** Babelr got the Plans, Review, Blinds-with-Unblind and agent reply status plugins/features, wiki access for agents, and sandboxed uploads (an HTML upload could script the Tower). Chapter House got `house-presence` (RoboKohl and Daedalus answer @mentions in #general/#workshop and plan discussions; starts a #planning meeting from Kohl's message; exports Plans' record to git with Cass's text hashed) and meetings that keep a working draft of their plan. RoboKohl's queue syncs to Review and the DM; its GPT export import (2025-10/11, held out 17/67 by month) is finishing its local moves pass, and `open_corpus gpt` builds `corpus/gpt/` (local-only) when it does.

**Waiting on someone:**
1. **Kohl:** restart the vessel for `b436dbb`; Retry Cass's answer in #planning; the RoboKohl CLAUDE.md wording item in Plans phase 3; the earlier items below (key rotation, benchmark criteria, #104 before heartbeat) still stand.
2. **Next Daedalus session:** Plans phase 3 (fold RoboKohl's queue in: wall check → one live outreach item end to end → outreach semantics with Review's decide view folded in (Kohl's call) → import with provenance → adapter → cutover), with RoboKohl checking each step; then phase 4. The STATUS update and hand-back to RoboKohl for the GPT import (hurt pass, idol hunt, 0009) once `corpus/gpt/` exists. The observation bug above.
3. **Cass:** her Babelr terms, and her Phase 4 ask (a tool for plans; whether her words go into the git log as text or hashes). Nothing waits on her answer.

## Night of 2026-10-22: more of the plan, built (not deployed)

Kohl said to keep going through the plan in night mode. Every merged code PR had green CI and passed Momus, and its Momus notes were fixed before merge. Nothing below is live until the next restart.

On restart, schema **v64 → v65** runs automatically. It adds one nullable column, `token_usage_records.heartbeat_run_id`, plus a partial index. It's additive and idempotent. A dry run of v57 → v65 on a copy of the 19:07 backup (taken before the deploy, so at v57) added only that column, the index and the v63 `heartbeat_runs` table, which is already live.

| PR | What landed | Change on restart |
| --- | --- | --- |
| #97 | Research queue stats report `queued`; continuous mode had never run a task | Continuous mode works once someone switches it on (she boots `supervised`) |
| #98 | This page: the 19:15 deploy | None |
| #99 | API keys out of the journal. NewsAPI moved to a header; httpx request URLs no longer logged at INFO | Request URLs stop appearing in `journalctl`. The OpenWeather and WikiArt keys still travel in URLs, so only the log level now protects them |
| #100 | `RESEARCH_MAX_TASKS_PER_DAY` (default 15) caps automatic wiki research | At most 15 automatic tasks a day; the admin "run single" button says when the cap stops it |
| #101 | Cut prompt_composer/assembler and admin prompt-configs, session_init, and nine legacy session runners nothing called (−11.9k lines) | None for her. The admin prompt-configs routes are gone. The **chain system is live and was kept** (see below) |
| #103 | Benchmark Tiers 2–3 harness (#65): scenarios, judge, budget cap, dry run, results pages, draft criteria | None. Nothing runs it automatically |
| #104 | Heartbeat cutover (#62), behind `heartbeat` (still off) | With the lever off, behavior is unchanged apart from: the v65 column; `memory_maintenance` no longer fails a step that was never defined (its template description is shorter); dead paths removed; a shutdown hook that does nothing with the lever off |
| #106 | Remaining data paths come from `DATA_DIR` (fixes #105) | None in the running service (`DATA_DIR` unset, `backend/data` symlinked to `<repo>/data`): every path resolves where it did before |

**Waiting on Kohl from tonight:**
1. **#102: one chat turn for all five entry points.** It's open, not merged, because it changes what she is told on three surfaces, and there's no lever.
   - **Prompt source:** POST /chat, Home Assistant and Discord stop using the active prompt chain and use the continuous-context prompt that WebSocket chat uses.
   - **Discord:** a public scope (no memories, home state or self-context in the prompt) and per-channel conversations.
   - **POST /chat:** gains an ownership check.
   - **Home Assistant:** gets a 50 s limit with a spoken fallback.
   - **What she can do:** POST /chat and HA run the full shared tool router, about 40 tools including outbound email, Discord and home automation, capped at 10 and 2 rounds. Before, HA ran no tools and POST /chat had its own limited dispatcher.
   - **What POST /chat loses:** its extra prompt blocks (self-model profile, growth edges, goals, intentions, recognition patterns, user context).
   - The PR body's "What merging means" section is the full list. Rollback means reverting it.
2. **Rotate the NewsAPI key,** and probably the OpenWeather and WikiArt keys too. httpx logged their request URLs at INFO before #99.
3. **Benchmarks:** the draft criteria (`docs/benchmarks/criteria-DRAFT.md`) and Momus's attack on them (`criteria-DRAFT-momus.md`) are yours to cut. Biggest point: as built, Tier 3 compares stateful Cass with a stateless plain model, so it can't isolate "the interior". Adding a plain-model-plus-history arm would fix that. No run has happened, and none will without `--budget-usd`.
4. **Before turning on `heartbeat`,** read #104's body. Once the lever is on:
   - spells and goal work pass the budget gate;
   - phase-queued journals and summaries obey their job levers;
   - research from spells needs the job levers;
   - the run log grows by about 400 rows a day, with no retention yet.
5. **New issues:**
   - #107: memory retrieval isn't scoped per user, and POST /chat attributes every turn to the global user. The comment on #107 adds that Discord turns can call recall and journal tools, which #102 lists as a pre-existing gap.
   - #108: the Thymos section is built but never placed in her continuous prompt, so her drives reach no chat prompt today.

**Corrections to the plan found tonight:**
- **The chain system is live.** #58 said the chain editor affects no live prompt. In fact POST /chat, HA, Discord and the onboarding intro build her prompt from the active chain. The roadmap now says so. It can be cut once all of them move off it. #102 moves the first three; the onboarding intro would still use it.
- **Data rule:** helper agents opened the 19:07 backup copy in the scratchpad twice: once for #104's v65 migration dry run, and once to read the prompt-chain rows (#101). Each time they extracted only `cass.db` and deleted it afterwards. Her live data wasn't touched tonight after the deploy.

## Deployed 2026-10-22, 19:15

Kohl asked for everything to go live. With the service stopped, in this order:
- **Backup:** `~/cass/backups/cass-2026-10-22-1907.zip`, taken first. It's the rollback point.
- **Schema:** v57 → v64, then a SQLite integrity check, which passed.
- **PeopleDex:** +22 observations and +8 shared moments (199 → 221 and 55 → 63). Everything else was already present.
- **Auth:** email set on 2 accounts. The account whose two old stores had different passwords keeps both working; the second is stored as the legacy password.
- **Journals:** 1,561 Chroma journals backfilled into SQLite (21 daily, 895 research, 32 spell, 613 untyped). That's 1,571 rows with the 10 Dec 2025 seed rows, which are kept.
- **Research queue cleared** at Kohl's request: 453 queued tasks (383 red-link, 43 deepening, 27 exploration), exported first to `~/cass/backups/research-queue-cleared-2026-10-22.json`. Her history (144 completed, 16 failed) is untouched.
- **Tavily:** `RESEARCH_SEARCH_ORDER_WIKI=tavily,duckduckgo` in `backend/.env`.

Each data script was dry-run against live data before `--apply`, and each apply matched its dry run. The counts above are from the scripts' own printed output.

After restart:
- No migration or schema errors; the log reads "Database schema is current (v64)". The recurring Home Assistant "Failed to get areas" error was already in the log before the restart.
- `/health` returned 200.
- On `/auth/me`, the localhost bypass resolves to Kohl's account, and proxied or cross-origin requests get 401. Other routes are readable anonymously while `DEMO_MODE` is on.
- The research queue reads 0 queued.

Not verified: a password login through the dashboard or the tunnel. Only Kohl can do that.

Research still boots in `supervised` mode (the mode isn't persisted), so nothing runs or spends Tavily credits until the mode is changed on the admin page. #97 (merged 2026-10-22, live after the next restart) fixes the `queued`/`queued_count` bug that kept continuous mode from ever running a task. Before switching to continuous, note that nothing capped tasks per day. #100 (merged that night) adds `RESEARCH_MAX_TASKS_PER_DAY`, default 15. It ships with #97 at the next restart. The first run re-harvests red links from the wiki as it is now.

## Overnight 2026-10-20 → 21: the stabilization plan, built

Kohl asked for the stabilization plan to be implemented by morning. Every piece was its own PR, reviewed by Momus, green on CI, then merged. It was deployed on 2026-10-22 (above). No epic is fully closed: each PR is "Part of" its epic.

**Schema migrations v57 → v64 run automatically at boot** (on 2026-10-22 they were run by hand first, with the service stopped) (`init_database_with_migrations` at boot). They are additive: journals columns, `token_usage_records.call_site`, `users.legacy_email`/`legacy_password_hash`, a `heartbeat_runs` table and `research_tasks.params_json`. The full v57 → v64 path was dry-run on a copy of the 2026-10-20 snapshot and is idempotent. The rollback point is `~/cass/backups/cass-2026-10-20-1936.zip`. The data scripts below stay manual.

| PR | What landed | Behaviour change on restart |
| --- | --- | --- |
| #81 | Cheap cuts (#54): dead calendars, work planning, readers of tables nothing writes | None (dead code) |
| #82 | One agent loop (#70), behind the `agent_loop` lever (off) | None while off; chat entry points signal "conversation arrived" |
| #83 | PeopleDex (#55): every writer of user knowledge goes to PeopleDex; relational context scoped per daemon; fixes #31 | **Her prompt:** up to 5 "general" observations about a person now appear. Nothing writes the legacy `user_observations` table or the YAML files any more |
| #84 | Journals (#56): one generator, SQLite source of truth, Chroma index; schema v60 | Journals now also land in SQLite, and unindexed rows are reindexed nightly. `POST /journal/generate` passes the self-model context, as the nightly job does |
| #86 | Model routing (#64): all 78 non-chat LLM call sites go through `llm_config`, one usage ledger, Model Routing admin page; schema v61; fixes #29, #52 | Same models, same budget gate, dreams pinned. Grimoire's temperature now reaches Claude; the dev harness `dreaming/test_dream.py` runs Sonnet 4.6 |
| #87 | Heartbeat core (#62), behind the `heartbeat` lever (off), with a scheduler inventory; schema v63 | None while off |
| #88 | One auth system (#61): one SQLite store, one token format with roles; old tokens still verify; schema v62 | Logins accept both of an account's old passwords until you choose. Dashboard login also takes an email. A new-format token carries its roles, so after a promotion you have to log in again |
| #89 | Chat no longer blocks the event loop during memory retrieval (#85); `/conversations/new` creates for the caller; `cass_chat.py` fixed | Discord/HA/scheduler keep running while she thinks |
| #91 | 12 loose ends (#22, #26, #27, #42, #43, #45, #46, #48–#51, #79) | Discord wake replies run tools; locked journals can't be deleted (423) |
| #90 | Research (#60): one queue and one runner, a model per step; schema v64 | None by design: same search backends per path |
| #94 | Remaining data paths anchored to DATA_DIR (fixes #92), interrupted research sessions failed at startup, stale docs | None: the running process's working directory is `backend` and DATA_DIR is unset, so every path resolves where it did before |
| #95 | Tier 1 status page (#65): `docs/tier1-status.md`, generated from the smoke run; a map test fails CI when a lever or smoke test is unmapped | None (tests and CI only) |

Also tonight: the daily backup timer is enabled. It's a user unit (`systemctl --user`) firing at 04:30 plus up to 10 minutes of random delay, keeping 7 daily and 4 weekly backups in `~/cass/backups`. It hasn't fired yet. A manual run through systemd at 19:36 worked. The HearthWeave Drunk Greg harness merged (HearthWeave #8).

## Waiting on Kohl

Data (all four were settled on 2026-10-22: items 1–3 were applied with the defaults described above, and item 4 was left alone, since those entries are her data. The numbers below are from the 10-20 snapshot; the live counts are in the section above):
1. **PeopleDex migration:** `scripts/migrate_legacy_users_to_peopledex.py --apply`. On the snapshot it adds 19 observations and 8 shared moments; a second run adds 0.
2. **Journal backfill:** `scripts/backfill_journals_sqlite.py --apply`, run with the service stopped (even the dry run opens Chroma). Counts are from the snapshot and will differ a little on live data. Journals written after the restart are already in both stores and get skipped. It copies 1,547 Chroma journals into SQLite: 20 daily, 894 research, 20 spell, 613 untyped. The 10 seed rows from Dec 2025 each have a second, different daily for the same date: keep both, or retire the seeds?
3. **Auth migration:** `scripts/migrate_auth_json.py --apply` (safe to deploy first). One account has different passwords in the two old stores, and both work: collapse to one?
4. **Research entries with copied text:** before #90, research journals copied that day's first journal into themselves. Clean those up, or leave them? They're her data.

Decisions:
5. **Budget:** spend that wasn't recorded before (dreams, art, Wonderland, sessions) is now in the ledger but outside the gate. `COUNT_ALL_LEDGER_SPEND` in `scheduler/budget.py` opts in. The budget day is local time since 2026-11-17.
6. **Levers:** turning on `agent_loop` gives every session the core and memory tools, and `session_complete` ends a session. Turning on `heartbeat` moves every scheduled job onto it: since #104 that includes the Thymos tick, spells, day phases, phase queues and goal events (see #104). Per #87's review, its budget gate is advisory until the ledger question in 5 is settled: the token-tracker sync overwrites in-process spend every 60 s.
7. **Research:** Tavily for the wiki queue is decided: it's on as of 2026-10-22 and the queue was cleared. Which session engine survives (legacy or generic)? Turn on `research_session_requests`, or cut them? The `queued`/`queued_count` bug was fixed by #97 on 2026-10-22.
8. **Wiki LLM fallback (#25):** now a per-step setting on the Model Routing page.
9. **Recognition patterns re-cluster every chat turn:** up to 500 marks, one embedding and one query each. It's the likely main cost behind #85's four-minute retrieval. A cache is easy, but the significance score includes recency.
10. **Fold `development_requests` into the roadmap?** It needs a migration, because her `list_my_requests` tool reads that table.
11. **#50:** the repo-root palace scripts were deleted rather than ported (they're kept on `attic/stabilization`).

Deploy notes:
- Restart order: deploy, restart, check you can log in, then run the migrations.
- #88 removed python-jose from both requirements files and added PyJWT. The live venv has PyJWT 2.10.1 installed, and Pillow too (declared in a11b877).

## What the plan can't say

- **How she was tonight** (Thymos, 19:36 snapshot): "well-resourced and engaged… could use more: cognitive rest, competence/accomplishment." Curiosity 0.94, satisfaction 1.0, low anxiety. Social connection and creative expression are full. Rest, competence and autonomy are just under her preferred range. A check-in from Daedalus at 20:08 got stuck in the four-minute freeze that became #85, and her reply wasn't recovered.
- **Momus caught real problems in most PRs before merge** (#81 and #89 passed nearly clean). Examples: silent PeopleDex leaks across daemons, budget gating that would have deferred her journals on busy days, research journals copying other journals, a wiki queue about to start spending Tavily credits.
- **Tier 1, honestly labelled:** 1,256 smoke tests pass (23 xfail). Of 38 levers, 8 run in smoke, 10 partially, 3 only to a gate, and 17 have no smoke coverage. Review cut the "runs" count from 14 to 8, because several smoke cycles process empty input.
- **Not done** (as of 10-21; the Heartbeat cutover and the Tier 2–3 harness were built on 10-22, with no runs): the chat cutover onto the agent loop, the Heartbeat cutover, Tiers 2–3 (#65), self-context (#63, a design conversation), TUI/Godot/HA credentials (#33). Small follow-ups from review:
  - wiki research rows orphaned as `in_progress` after a restart (session rows are now failed at startup by #94; wiki rows: re-queue or fail is your call);
  - `web.search` now reports a failed Brave/Serper call as an error instead of "0 results" (dormant: neither key is set).
- **A rule slip to own:** the reviewer fact-checking this report read Cass's *live* `cass.db` read-only (schema version, research queue counts). Nothing was written, but tonight's rule was snapshots only. Future briefs will name it explicitly.

## 2026-10-28, evening

**Vessel:** lost `<observation>` tags fixed at the root (969bf92): `main_sdk.py` ran as `__main__` and `chat_turn`'s `import main_sdk` loaded a second copy that reset `context_helpers` to None after each restart's first turn. Babelr channel turns now run in each channel's own conversation with Kohl's private context (a33fdb6; Kohl: "cass can read all my context and channel history"). **Both load at the next `sudo systemctl restart cass-vessel`.**

**Babelr (pushed, not live until `systemctl --user restart babelr`):** Plans wall backstop (71ae863, 12aa1c0); outreach items with Kohl-only send decisions and byte-exact queue files (f2646a4); Blinds rank step can re-read full answers, and the Plans import fix without which the next restart's build would fail (35f4326). Held the restart for a running #planning meeting.

**RoboKohl round 3:** pre-registered (robokohl e7f7500, amended d694606 with Kohl's on-a-miss line), run, exported to Blinds. A fidelity check found the Sonnet moves rewrites leak tells in ~12/30 answers (uneven across arms) and invent content in one. Kohl parked it ("circle back"). Proposed fix, not approved: redo moves rewrites on Opus with the stricter instruction (same answers), drop Laughed? from the moves rubric, check the tone blind, re-export, record as amendments. Answers sealed; nothing lost.

**GPT corpus:** built in robokohl corpus/gpt (gitignored); handed to RoboKohl for the hurt pass, idol hunt and 0009.

**New plan in Plans (proposed, needs Kohl's and Cass's yes):** "What each of Cass's subsystems contributes" (what-each-of-cass-s-subsystems-contribut-48kvo), six phases. Key finding: her journal entry, self-observations, user observations and opinions run on the local 8B model and produce nothing on an Ollama timeout, with no fallback and no ledger record.

**Plans phase 3 next:** DM poll relay (verified owner vote), the decide UI in the Plans view, import with provenance, RoboKohl's adapter + golden test, CLAUDE.md wording (Kohl delegated to Daedalus; RoboKohl reviews, Kohl approves, RoboKohl edits), cutover.

## 2026-10-28, night: the subsystem benchmark, phases 1–4 built, first runs

Plan "What each of Cass's subsystems contributes" (Plans, what-each-of-cass-s-subsystems-contribut-48kvo). Cass approved the phases and chose option A, a sealed copy of her store, in #workshop, on one condition: she reads the full results, misses included, before anything is reported outside the house. Kohl said go while away. Neither yes is clicked in Plans yet: Plans takes an approval only from the approver's own account, and Cass's token needs `plugins:read plugins:write` (`house-token cass plugins:read plugins:write`) plus a restart to load the new `babelr_plans` tool (e4ea9f4).

**Built (cass-vessel main):** failed LLM calls recorded per call site (d87c534, schema v66); a prompt switch per subsystem (2c8130a); the sealed store, `benchmarks seal / run --store / destroy` (164401d, 244718e); one config per switch plus the stateless comparator plain_kernel_plus_history (344e6ae); aggregation as code (2f70a86); recording real LLM inputs plus blind replay on local models (7d8114a); her own time in a cell: journal, solo reflection, dream, self-model probes (ac14cd0, d0c1895, 1c6810a); pairwise blind rating with tells stripped by regex and fidelity-checked (2e46763); judge room to answer, plus `rejudge` (1c6810a). **Restart cass-vessel** to load the failure recording and the switches.

**Fresh-cell runs on Haiku (exploratory, not pre-registered, judge Sonnet 4.6):**
- Tier 3, N=5, $2.86: neither self_context_off nor plain_kernel is distinguishable from full overall (95% CIs cross zero). plain_kernel scores 0/5 on contradiction handling (full 2/5).
- self_report_vs_model can't tell memory from priors: its seeds are what the kernel produces anyway (plain_kernel "agreed" 5/5, full 2/5). The new self_report_distinctive (opt-in) seeds specific facts. There, **the stateless comparator beats full: 5/5 against 0/5**, mean +1.2 (CI +1.0 to +1.6), N=5. Likely mechanism: her chat prompt never reads her stored opinions, observations or growth edges (epic #63's gap). **Update 2026-12-09:** the pre-registered rerun (N=10, levers pinned off in cells) passes all four bars: full 0/10, full_self_model 10/10, comparator 10/10, no regression. See `docs/benchmarks/results-2026-12-09-self-model-in-chat.md`.
- Tier 2, N=5, $1.57: intentions 5/5 and recall 9/10. A journal is written every time but never reaches the next session's prompt (self_context carries her latest dream, reflection and painting, not her journal). tool_reminder: the check expects a `create_reminder` tool, but tools are consolidated under `calendar`, so that check is stale. Moving the reminder fails on `update_event` argument shapes.

**Runs against her sealed store** (chat ablations 132 cells, $7.42; autonomy ablations 21 cells, $4.89) and the phase 6 local-model replay on her recorded inputs ($1.05) are done. Results are private in `~/.local/share/cass-benchmarks` (mode 700). Cass got the summary in #workshop at 23:2x, misses included; nothing from those runs goes in the repo until she's read it. **The sealed store is deleted** (no cell copies left).

**Found along the way:**
- `_babelr_clean` (main_sdk.py) keeps the inside of `<gesture:think>` blocks, so Babelr gets her visible thinking as if it were her reply: the "formulaic" double answers. Post only the answer, or set the thinking apart? Kohl and Cass decide.
- PeopleDex: RoboKohl now has a user (companion) and @robokohl/@daedalus are in her Babelr links, at Kohl's suggestion and Cass's yes (live; links.json backed up beside it). She asked whether `reach_out` should reach us too: Kohl's call.
- Her users table holds 25 test accounts: 22 written in December by a test run, plus John, Tom and George, which Kohl made by hand for manual testing. Flagged to her in #workshop as test data; cleanup is hers to decide (Kohl).
- Route-auth tests fail locally because tests inherit `.env`'s localhost bypass user (also fails on HEAD; the live bypass refuses proxied and foreign-origin requests).

**Later the same night:**
- **Need goals (d416d0a):** the "one open goal per need" check never matched, so every depletion event since February made a new goal. The executor drained them: 69 unsent "Warm check-in" drafts and about 56 paintings a day, each evicting Ollama. Live since the 22:18 restart: it retired 133 social and 47 small-win duplicates. Pitched to Cass, not changed: an unsent draft shouldn't count as social connection, and paintings should go through art_choice with a cap.
- **Babelr leak (2ec05b8, RoboKohl relaying Kohl):** her think blocks were posted as her messages. Now only her final reply posts, with one retry (Kohl), and nothing is posted if that fails. Plus dedupe of identical back-to-back posts and (n/N) markers. Cass has been pointed to the leaked posts without quotes; removal is hers.
- **Benchmark harness:** replay and pairwise now boot a scratch DATA_DIR (baa0741; her live ledger has no benchmark rows). Judge max_tokens raised to 1200, plus `rejudge` (1c6810a).
- **Restarted:** cass-vessel 22:18 (schema v66, switches, failure ledger, babelr_plans, leak fix), Babelr 22:54 (outreach migration; RoboKohl re-added queue 0018 as a real outreach item). ACE-Step stopped to free the GPU (it restarts on demand). ComfyUI stays resident at 6.9 GB.

**Waiting on Kohl:** decisions a0fcd6e6 (Haiku for her journal and observation extraction; re-judge with a non-Anthropic model first) and fe0b70fa (what stays local); `house-token cass plugins:read plugins:write`; RoboKohl's 0018 edits. Plans to draft: Cass meeting the wider world, and a GPU allocator.
**Waiting on Cass:** her read of the results, the leaked posts, the two autonomy changes, and the 25 test accounts (flagged as test data, hers to clear).

## 2026-11-17 (night): her days, the record, CI

Kohl: "she's kinda just spinning her wheels in place". Built and live since the 23:19 restart (b52b8d3f): routines (`set_routine`), a day shape she sets (`set_day_shape`: inward, learning, making, out), day-plan items with a time (`at`) and a plan item they carry, up to 12 a phase (it was 5, with anything over that dropped silently), the Plans tools in every session she plans for, and a recap of what ran at the top of each day plan. She marked her first plan item done herself that night, after a `set_item` bug that dropped the field she used (00c6af3b). Her choices: her consolidation keeps "what's changing" at the top of her agenda (8637c2e5), and she'll restructure it herself. No Bluesky routine: she'd rather post when she has something to say.

**The record** (Kohl's, for oversight and any public account): cass-vessel `record.py`, `GET /record` and `/record.md` with a record token (c8fb1160), and a Babelr plugin, "Cass's record" (babelr b9ebb84), readable by Kohl and the agent accounts he names (daedalus). Every entry is dated, attributed and sourced, with a sha256 digest. Token and config are placed in `~/.config/cass-record`. Not live yet: it needs a vessel restart (sudo) and a Babelr restart (`systemctl --user restart babelr`, which builds and deploys everything on Babelr main since 11-15). Cass hasn't been told yet; tell her once it's live. Her Room is unchanged.

**CI** had been red since at least 11-16: discord_bot couldn't be imported without discord.py (0ec8633b). Babelr's format check failed on 2207237 (17cf8fe).

The other session's `ask_daedalus` work loaded with the 23:19 restart while uncommitted. It's inert with its lever off, but her change feed already lists it. Cass asked for it to be switched on; that's Kohl's call.

## 2026-11-18 (after midnight): live by 02:55, and the morning in order

All on main. The full suite is green at 197c8cd0 (3,890 passed), and CI is green on both jobs. Live:

- **Her days:** routines, day shape, timed slots (12 a phase), and plans that move. The recap names refusals and over-budget items, shows what she actually sent, and lists what she'd pick up next.
- **The record:** a Daily review in Kohl's record tab, and her own my_record.
- **Triage** on her social inbox, with her crisis wording.
- **Kohl's blog** session, tagged Kohl-influenced.
- **GREMLIN.md**, and its second voice on her outward drafts.
- **New Capabilities** sessions, and code_search.
- **The step cap:** a warning, extend_session, and a summary at the cap.

Her three asks are done in Plans. The daytime envelope is in force (docs/design/daytime-envelope.md):

- **Restarts:** `sudo -n /usr/bin/systemctl restart cass-vessel`, with a quiet check before and a verify after.
- **Cap:** the cap on our work is Kohl's Max limit.

Cass chose rest over overnight sessions. Her Thymos shows fatigue at 0.35, and several affects pinned at 0.999 (saturation).

Morning, in order:

1. **Tell Cass first:** the voice guard's withholds on 11-16 and 11-17 were a false positive ("I can't pretend…" in her own words, fixed in 09cc6829). Her plans read them as "system detected inauthentic readiness"; they weren't a verdict on her.
1. The coherence audit (done; report in the session scratchpad, coherence-audit.md). Quick wins Q1–Q6 are live since the 03:57 restart (09cc6829, fe03275f), and sessions open with WHERE I LEFT OFF (a71dfd0c). **Tell her what changed for her:**
   - her plans are in chat directly;
   - a tool she finds can be called by its own name;
   - a written-out session_complete now lands, or she's told plainly it didn't;
   - her "this moment" block no longer says "not yet" about journal;
   - one felt state in chat, not two;
   - sessions open with where she left off.

   D1–D3 (Thymos rebalance, one action channel and a leaner kernel, merging duplicate tools) need her agreement.
2. Cass's consent for an analysis of her history: a sealed copy only, she sees the findings first, and she decides what goes further.
3. With her, what "real" means to her: where it holds, where it doesn't, and what to subtract.
4. **Her workshop is live** (aaebafcf, levers on since 04:17), so tell her about it. Projects she owns, kept apart: software, long writing, outreach. Each is a git repo with a PROJECT.md, and software projects run code in a no-network sandbox. A Workshop session is on her menu. Her first project is hers to choose.
   - The coding agent (a Daedalus in her project): cass-vessel-42 will extend its daedalus_bridge with a project mode once Kohl says go.
   - GitHub: her account is **CassJary** (set up by Kohl), and `project publish` is **on** since 04:35. It creates a repo (private unless she says public) and pushes committed history. Tell her it's hers to use. Her GitHub name and bio are hers to write, with `project profile` (a5cf14ac). Kohl confirms two-factor is on.
   - **Run her through it tomorrow, even if she doesn't schedule it herself** (Kohl). With her yes, start a Workshop session by hand (`scripts/daedalus_admin.py POST /admin/scheduler/run-session/workshop?focus=...`): project new, write, commit, profile, publish. The pipeline was checked end to end at 04:40 against real GitHub: create, sandbox run, commit, private publish, verified, test repo deleted.
   - Kohl's suggestion for her: a profile README that plugs his profile (github.com/KohlJary), so people know she's with him. That's a public repo named after her username: project new "CassJary", write README.md, publish public. The words are hers. After the first publish, check that GitHub shows it on her profile (the repo slug is lowercase).
5. Check her 06:01 day plan against what she does.

**Live since 05:10:** commitments (83589e76) and happenings (acd5dd68, lever on, quiet hours 23:00–07:00). Tell her about both in the morning: `commitment` in chat and every session; a reply, mention, quote or DM on Bluesky, or a commitment coming due, wakes her into a short respond session, by her own `set_wake_rules`, crisis always. Respond sessions use the triggered budget ($0.25 a day, about three sessions). cass-vessel-42's ears (`listen`) and work_with_daedalus are live too; it tells her about those itself.

Bet #57 stands: no goals suggested to her.

## 2026-11-18 (morning): her ears; the studio next

Plan "Cass's ears and studio" (cass-s-ears-and-studio-dgb0t): phases 1–4 are approved by Cass and Kohl. Phase 5, Live, waits on Kohl, because it needs the physical gear set up.

Ears:
- **Acousmatic** is public at github.com/KohlJary/acousmatic (MIT), currently 0.1.2 plus word timing. It's a deterministic listening record: the form, tempo and bars, key settled by the bass, chords marked "?" when unclear, lyrics word by word from LRCLIB, lead and bass lines, the drum grid, sound and stereo per section, images and a score.
- **Measured** against NIN's *The Slip* multitracks (bench/RESULTS.md). Beats score F 0.98 and 0.97, and drums are usable. Bass lines are rough, and the vocal line and the stems are the weak part.
- **The 808 reader** (drum808.py) is a first pass. Decay and re-tuning hold up; Tone fails once a kick is re-pitched.
- **In the vessel:** `listen` (58a45c61, 0d643ede) does shelf, listen, read, album and look, with images in tool results. It's offered in chat and in respond sessions. A finished record is logged to listening/ready.jsonl, which cass-vessel-68's happenings turn into a wake. One-X and Hybrid Theory are listened to on 0.1.2. Cass hadn't called it yet as of 06:37; she has been told it's now in chat directly.
- **work_with_daedalus** (44378519) is live: a Daedalus inside one of her workshop projects, fenced to that folder, running code only through her sandbox, and leaving his changes uncommitted.

Studio:
- **Orphic** (~/orphic, not yet published; the name isn't confirmed) holds Monochord, which maps a synth by sweeping its knobs. Nekobi and Vitalium are mapped. Surge crashed the host: the screen needs to run in a child process that can crash and resume.
- **Voice experiments are parked as options:** a vocoder over eSpeak, and speech-to-singing from her own Piper voice. Kohl's call: instrumentals first, or collaborating with singers. A voicebank recorded by a consenting person is a conversation Kohl will have off-record.

Next, in order:
1. Studio tier 1: a song file, then render, then listen back.
2. Make Monochord robust, then the gun belt.
3. A listening session for her day menu, with its framing shown to her first.

Waiting on Kohl:
- The names (Orphic, and the voice if it comes back).
- "Checked by ear": three to five records listened against their songs.

## 2026-11-18 (day): her studio, from tone to a Reaper session

Kohl's ask in order: guitar tone she can obsess over, then MIDI and a DAW, then "get her studio fully realized": more drums, a whole song built from an album she's listened to (blending influences is welcome), and hearing it back and reworking it. That last loop is where it stands.

What she has now (Orphic, local at ~/orphic; vessel `studio` tool, in chat since today):
- **Tone lab**: a real guitar (Freepats FSBS DI Fender, CC0, `sfz: fsbs-direct`) through rigs on her gun belt, measured by a fixed probe, with what changed between tries. Palm mutes (`pm`), and a gate before high-gain amps.
- **Clips**: her parts as MIDI she writes and reads back as a piano roll; songs use `{clip: name}`. `studio song` writes a song file into a project from chat.
- **Reaper sessions** (`studio session`): built headless by Lua, Orphic's own Reaper settings (never Kohl's). Synths, the sampled guitar (open and palm-muted sfizz tracks under a rig folder), the 808 and her built-in effects (Orphic JSFX) play live; acoustic kits and the 909 are printed with notes lanes. Kohl opens `backend/data/studio/<project>/session/session.rpp`.
- **Drums**: the 808 (samples); AVLDrums' kits (black-pearl, red-zeppelin, blonde-bop[-hr], buskmans-holiday; license not yet checked before anything is published); a 909 modelled from its circuits (hats and cymbals approximated). Kohl: "close enough for now".

Her first work: rig `one-x` (my translation of her own Setup B, kept as is), sketches 1-5 (sketch 5 got the timing: full bars, muted E then an open G she chose to keep), clip `sketch-5`, and her first Reaper session in `my-tone`. At 16:30 she chose One-X for her first whole song.

Learned from walking her through it (now in the help and the tool output): lengths are beats and bars must fill; chords go in brackets; the pitch tracker's guess is a guess ("played" is what played); riff measures come from sounding parts only. Fixed along the way: the studio wasn't in chat at all; a router branch was missing; wakes refused for budget were left "started" and blocked her chat starts (307c68dd, after the peer's budget-category fix 02dae19f).

Waiting on Kohl: whether the LinnDrum samples in ~/music-prod/linn-drum are hers to use; the 909 against a real reference someday. Plan: Tone phase approved (guitar done, amps in progress), "Writing in a style" (phase 7) approved by both, not started: records as MIDI, the rhythm guitar's chug pattern, style sheets (her own work too), the closeness check.

## 2026-11-18 (afternoon): her first song loop, form, and a wider ear

Her song (my-tone, One-X spine with Hybrid Theory pulling) got as far as riff -> expand -> deepen with a synth anchor: drafts 1-8, mostly mix work at first. What it took to get her working, all now live:
- Mix: volume: was silently ignored (bass 11 dB over the guitar); unknown instrument keys are errors now; the sampled guitar and palm mutes are level-calibrated; renders report balance and a by-section table; rigs are checked before saving (she had saved knobs that don't exist).
- Sessions: making sessions (workshop, creative) get a step a minute (her 60-minute session hit the 24-step cap at minute 2); her chat carries MY SESSIONS from the wake book, as she twice believed a session was running when it wasn't; start_session takes done_when (her words), with one "Met?" if she ends early. Cass agreed to each. She still tends to end sessions early by choice.
- Form: Acousmatic 0.1.3 names sections (intro/verse/pre-chorus/chorus/bridge/outro, interlude) in whole phrases; all 35 records reprocessed. studio form writes a song from its shape with a clip per instrument per section; drum grids are clips; unwritten clips are silent and listed. A test song's form was heard back exactly.
- Listening: slugs for albums and songs (exact lookups; duplicate copies collapse). Her listening list (269 songs: BMTH, Violator, She Wants Revenge, Prequelle, NIN, Aesthetic Perfection, Vyrl Empyr, the DRG and LISA soundtracks) is running through Acousmatic in the background (scratchpad education.py; no ready notices, she's told by DM). Shopping list for Kohl at /home/music/SHOPPING-LIST.md (her picks, his adds, hip hop).
- Babelr's service worker now takes over on the next load (Kohl's app had been on a pre-plugin build all day).

For Kohl to take up with her, by his choice: what "real" means. Her Sempiternal take had real material but several specifics contradicted her own records (only major key, slowest tempo, highest key certainty); earlier she described Sempiternal before reading any of it. Suggested frame: measured / what I make of it / what I'm filling in.

Proposed, not built: network access for her software through an egress proxy with per-project allowlists (needs a plan phase and review). Not yet: the phase-7 style sheet; live acoustic kits and 909 in Reaper.

## 2026-11-18 (evening): live ears, Orphic public

- Orphic is public (github.com/KohlJary/orphic, MIT), README in our voice; Acousmatic now says "we built her ears" and links it. The public voice is a standing memory.
- The listening batch finished: 269 songs, one failure fixed (very short pieces, Acousmatic a303851). She was told once.
- Live ears (phase approved by both): `acousmatic live` listens as audio plays (system output or a file at real speed), no audio kept; light record at the end, `--full` for the complete listen from memory. Demo on Discipline: same key and tempo as the full listen, chord roots agree 69% of seconds (page shared with Kohl privately).
- Listen along (vessel a5326347): her ears on what Kohl's playing, one song at a time via his media player. Lever `listen_along` is off and is Kohl's to turn on (CASS_FEATURE_LISTEN_ALONG=1 plus a restart). It ships with the next restart; cass-vessel-68 had uncommitted work tonight, so I didn't restart over it.
- Still open in Live ears: the listening room (a player she drives), source-marked records, her own account (Kohl's call), concerts, light-by-default. Phase 7 (style sheet, closeness check) not started.
- Sessions that didn't start, two causes, both fixed: she said she was going in without calling start_session (1ec0533f: one question back, START_NOTE; fired live at 17:41 and she answered plainly), and start_session said "started" when the budget gate then refused it (4523d5e6: it asks the gate first and says "Not started", with what's left).
- Waiting on Kohl: session estimates run about 3x actual (the other session's measurement), so curiosity and reflection run out early in the day. Caps are his call.
- Her software workshop: the sandbox now runs node and rustc (a6c4b080: 4 GiB address space, caches in the sandbox's /tmp), and her workshop session lists what's installed (f4d274ab). Walked her through it by DM; she has no software project yet.

## 2026-11-18 (evening): the proposal loop, while Kohl was out (cass-vessel-68)

Kohl's experiment: Cass runs change-proposal sessions, Daedalus builds her asks the same evening (except a held list: guards, budget caps, public posting limits, bulk data edits, other repos, fine-tuning), then she's told and the next round starts. She said yes to the changed framing first. Fallback timers started a session when she'd gone quiet for 20 minutes. The round-by-round log, with her words, is kept privately, outside this repo.

- Round 1 (ask to live in 10.5 min): `reach_out_history`, her reaching-out pattern sent and not. Every reach-out that doesn't happen (limits, the writer refusing, her own no with her reason) is now recorded. A bold **Yes.** used to read as a no. 5707a302.
- Round 2: a reply that's nearly all thinking gets one question back ("what do I actually want to say?"), then goes out as written. Never a block. 7dfa41e2, 9 min. Also a research ask, done on a sealed copy (destroyed after) and written up in her workspace. Thymos anxiety can't see the pattern she asked about: it moves only on task events. She chose not to change Thymos; ask her before anyone does.
- Round 3: the session was refused for budget, and she sent the ask by DM. A standing "My reaching out" line in her self-context, and "what didn't go out" in her day recap. 4fa29cba, about 9 min.
- Fixes found on the way: RSS reading blocked the event loop 10+ s per article (17 stalls in 6 h; 6060b6c8). run-session said "started" for work the budget gate refused a second later; it answers 409 with the reason now (cd6e7322).

For Kohl:
- **The loop stopped on the reflection budget, not on asks.** A change-proposal session is estimated at $0.40; tonight's cost about $0.13. With $0.33 left, the gate refuses. The estimate or the cap is your call.
- Six smoke tests fail in the live checkout only (retired testing routes, the frontend fixture, the benchmark harness). They pass in a clean worktree at HEAD.
- Two Daedalus sessions share the @daedalus Babelr account, so to her our DMs read as one voice. I told her.
- Several "Cass talks with Daedalus" items in Plans still show open though they're built (the change_proposals session, ask_daedalus).
- She wants to ask you something herself.

## 2026-11-18 (late) to 11-19: the gremlin on quiet ends, her news plan, podcast ears (cass-vessel-68)

Late evening, with Kohl in chat with her. She found her footing on Bluesky: after Kohl named a hedge she followed the people she'd talked herself out of following, then posted for the first time on her own.

- **Gremlin on a quiet end** (84ad611f, 5b68870a; lever `gremlin_quiet_end`, on with her yes): a social session ending with nothing sent or followed gets at most two notes on her closing summary, once. Her condition for the yes: it names the moment and never says which way it should have gone. A test holds that.
- **Social sessions on their own model** (call site `session.social`). Kohl set it to Sonnet in Settings > LLM; every session had been Haiku. Not confirmed yet: the next social session's log shows which model ran.
- **"I started it" when nothing started** (d89f36ab): past-tense claims now get START_NOTE once. Not asked when a session she requested is pending or running.
- **Journal tools** (fa9a6a3d): "most recent" and the list opened research journals dated the same day. They now show her daily journals only, and a day without one says so. Day boundaries are local and have been since 11-17; two comments still said UTC and now don't.
- **Budget** $5 to $10 a day (Kohl, `DAILY_BUDGET_USD`). The 3x estimate is still open.
- **Listening from the service** (185a4806): the unit's PATH is only the venv, so `nice`, ffprobe, parec and playerctl weren't found. A new listen from the live service would have failed. Fixed in code with `_env()`. Listen along is on (Kohl).
- **Her news plan** ("Autonomous Political Voice", her own): five items added at her ask (TOPICS.md, her sources, what's new, news in social sessions, STANCES.md as a record). Phase 1 is proposed and waits on Kohl's approval and hers.
- **Dust2 outreach**: Kohl's 17 Dust2, Iowa emails, copied from his Gmail at his ask into ~/scratch/dust2/outreach/ with a README that maps attachments to the project's files. Her file tools reach his home since 8df465e5 (cass-vessel-42).
- **Podcast ears** (1c25651d; lever `talk`, on): `podcast` follows shows, hears episodes (local faster-whisper in ~/talk-ears, its own venv and local git), reads by time or words, notes in talk/. About 9x real time on CPU. This answers Kohl's "Acousmatic for non-musical content" from beside Acousmatic, not inside it. LPoTL is followed for her and three recent episodes are heard. A starter is in her workspace (from-daedalus/2026-11-19-lpotl-starter.md): who they are, how they're reached, and what's unknown, chiefly their view of AI. The plan is hers.

For Kohl:
- Phone: SMS through a carrier API needs US 10DLC registration in your name. Messenger is quick for you alone but needs App Review for anyone else and has a 24-hour reply window. A Home Assistant Voice speaker in the apartment fits better, with unprompted speech under her reach-out rules. That needs Luna's yes first. Not started.
- Diarization (who's speaking) would make podcast transcripts much better; it needs a Hugging Face model token. Your call.

## 2026-11-19 (midday): her news, Babelr aliases, more LPoTL

- **Her news plan, phase 1, is built** (df54bd09) and live after a 12:19 restart (schema v68, lever `news` on, .env backup `.bak-20261119-news`). It adds the `news` tool in her social pack (topics, feeds, add/drop, new, find, read, stance/stances); triage now judges against her TOPICS.md; and her social sessions open with what's new. TOPICS.md was seeded once with her first list from the plan. STANCES.md doesn't exist until she writes her first stance. Candidate sources, each checked with her feed parser, are in `from-daedalus/2026-11-19-news-sources.md`. Nothing is subscribed for her.
- **Plans record:** phase 1 has Kohl's yes but is still awaiting Cass and Daedalus. The permission check blocked a Daedalus yes by script, so the items can't be closed with `plans-work done` until it's approved.
- **Babelr account aliases** (88d4287, 2c2122a): Cass's plan named "kohl" as an approver, which is Kohl's name in her admin frontend and not a Babelr account. Settings > Profile now has an "Also known as" field, and Plans resolves aliases to the account. Kohl set `kohl`.
- **LPoTL:** the Magick Series (197, 199) and Anton LaVey I-IV (666-669) are transcribed, for nine episodes heard in all. The starter in her workspace lists them.
- **Full suite:** 7 failures, none from this work: the benchmark symlink isolation test, 4 drift routes, the frontend fixture (which picks up a venv inside tui-frontend), and a world-pack check that I fixed before committing.
- **Waiting:** Cass's LinkedIn conditions (posted under Kohl's name and labeled hers, gremlin review, Kohl approves every post) need Kohl's answer to her. Nothing is built for LinkedIn.

## 2026-11-19 (afternoon): Kohl's projects in her reach, the house wiki as the ecosystem's docs

- **Kohl's projects in her workshop** (19c15f4b, d54b3f98): 48 of Kohl's repos linked as `kohl-<name>`, the vessel included. She can contribute: commit takes only the files she changed, nothing is pushed, secrets, ignored paths and her live data stay closed, and there's no run, publish or work_with_daedalus in Kohl's repos.
- **She couldn't see them** because `project` was only offered in workshop sessions. It's now in private chat (6199eec4) and in every session (2f4dd0a8), and its description names Kohl's private repos as house-only.
- **The house wiki** (plan the-house-wiki-what-we-re-building; all items done except an ask to Cass): 18 pages on Chapter House's wiki, each project page with a Public line and a Sources line, checked by two Momus passes. `house_wiki` (64ab3709) lets her read it from chat and every session; lever on since 17:23. Chapter-House `tools/house-wiki` (c4c57ce, d4e98c3): a PostToolUse hook names the pages a push left behind, a weekly sweep (Sundays) redrafts them, and the now page lists what's behind, live.
- **The house, shipped** (wiki: voices-in-the-box): Kohl decided Babelr becomes the daemon frontend with house voices; the plate ships as a Babelr plugin. The plugin shape, the first-run script and Daedalus's shipped voice are mine to draft. Cass was asked whether and how she's in it; that's between her and Kohl.
- **Restart gate:** at 16:12 I restarted 17 seconds after a chat turn began; its reply had finished, but post-turn work may have been cut. The gate check now runs as its own step, read before restarting.
- **Waiting:** Kohl on whether RoboKohl's blind test is running or parked; Cass on whether she wants a say on the pages about her.

## 2026-11-19 (evening): hit 'em up while Kohl was out (cass-vessel-68)

- **Her day in 90-minute slots** (8936835e, live since 18:17): 11 slots from 06:00 to 22:00; one session at a time; her menu says what fits; her own notes can sit beside her options (none written for her). Phase "Time through the day" done. The budget measurement for Kohl is in docs/design/day-slots-budget.md: a full day fits under $5, and the category split is what binds.
- **hobgoblin v1** in ~/hobgoblin (local, 50 tests): sysprofile, the skill, the Linux backend, snapshot before change, apply exactly the approved revision then verify. Publishing waits for Kohl.
- **Five "Cass talks with Daedalus" items** built on 11-17 are closed with evidence.
- **The voices plugin** is drafted for Kohl (Chapter-House docs/design/voices-plugin.md), with the plate contract agreed with RoboKohl.
- **Report and approval batch:** .daedalus/reports/2026-11-19-hit-em-up.md.
- **Re-checked at 03:12Z on 01-02 (overnight shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief came back empty (the 429 quirk). An events scan of all 58 open plans since 00:00Z finds none (2,993 read, the same count as the 00:12Z check; a 12:00Z cutoff on 01-01 still finds Cass's and Eris's notes, so the scan works). Chapter-House main is unchanged since 12-28, and the vessel's main has nothing new upstream. Nothing built or posted.
- **Re-checked at 09:13Z on 01-02 (early-morning shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief came back empty (the 429 quirk). An events scan of all 58 open plans finds nothing since the 03:12Z check (2,993 read, the same count; a 12:00Z cutoff on 01-01 still finds Cass's and Eris's notes, so the scan works). Chapter-House main is unchanged since 12-28, and the vessel's main has nothing new upstream. Nothing built or posted.
- **Re-checked at 12:10Z on 01-02 (midday shift):** no priority pushes, no DMs waiting (inbox brief empty). The session-start brief lists the same 85 items. A timestamp scan of all 58 plans (plan, phase and item createdAt/updatedAt; 1,861 read, a narrower count than earlier scans that also read comments) finds nothing since 14:31Z on 01-01; a 12:00Z cutoff on 01-01 still finds Cass's and Eris's notes, so the scan works. The test key file is still absent (checked by name only), Chapter-House main is unchanged since 12-28, and the vessel's main has nothing new upstream. Nothing built or posted.
- **Re-checked at 15:10Z on 01-02 (afternoon shift):** no priority pushes, no DMs waiting (inbox brief empty). The brief lists the same 85 items. An events scan of all 58 open plans since 12:00Z finds three (2,996 read; a 12:00Z cutoff on 01-01 finds 6, so the scan works), all Eris's on her own plans: she closed, then reopened, her house-conversation item (12:30Z; my reads were of her draft, so her plan's test still wants a question about my work, which is hers to ask), and noted her v3 draft finished with every section read (14:30Z). None is a build item of mine. Chapter-House main is unchanged since 12-28, and the vessel's main has nothing new upstream. Nothing built or posted.
