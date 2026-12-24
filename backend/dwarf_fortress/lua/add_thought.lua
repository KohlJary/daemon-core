-- add_thought.lua: write ONE emotion from a promoted conversation into DF's own emotion system,
-- through DFHack's add-thought (thought "Talked", about the adventurer). A world edit: not a
-- connector script; promote.py runs it behind the df_promotion lever.
-- Arguments: unit id, emotion (a df.emotion_type name), strength (1-100).
-- From df-lab's writeback.lua (2026-12-09).
local json=require('json')
local id,emotion,strength=...
local u=df.unit.find(tonumber(id) or -1)
if not u then print(json.encode({error='no such unit: '..tostring(id)})) return end
if not df.emotion_type[emotion] then print(json.encode({error='not an emotion: '..tostring(emotion)})) return end
local s=tonumber(strength)
if not s or s<1 or s>100 then print(json.encode({error='strength is 1-100'})) return end
local adv=dfhack.world.getAdventurer()
reqscript('add-thought').addEmotionToUnit(u,'Talked',emotion,50,s,adv and adv.hist_figure_id or -1)
local last=u.status.current_soul.personality.emotions
last=last[#last-1]
print(json.encode({written=true, unit_id=u.id, emotion=df.emotion_type[last.type],
  because=df.unit_thought_type[last.thought], strength=last.relative_strength, year=last.year}))
