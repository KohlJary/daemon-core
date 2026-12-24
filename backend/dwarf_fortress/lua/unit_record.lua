-- unit_record.lua: everything DF records about one person, as JSON, for promotion (promote.py).
-- Read-only. Not a connector script: promotion lives outside the connector, behind df_promotion.
-- Argument: a unit id, or part of a name (the nearest living unit whose name contains it).
-- From df-lab's persona.lua (2026-12-09), with the subject of every feeling and the killer of kin.
local json=require('json')
local U=dfhack.df2utf
local arg=table.concat({...},' ')
local adv=dfhack.world.getAdventurer()
local u
if tonumber(arg) then u=df.unit.find(tonumber(arg))
else
  local best
  for _,x in ipairs(df.global.world.units.active) do
    if x~=adv and dfhack.units.isAlive(x) and U(dfhack.units.getReadableName(x)):find(arg,1,true) then
      local d=adv and (math.abs(x.pos.x-adv.pos.x)+math.abs(x.pos.y-adv.pos.y)+100*math.abs(x.pos.z-adv.pos.z)) or 0
      if not best or d<best then best=d u=x end
    end
  end
end
if not u then print(json.encode({error='no such unit: '..arg})) return end
local hf=u.hist_figure_id>=0 and df.historical_figure.find(u.hist_figure_id) or nil
local function hname(h) return U(dfhack.units.getReadableName(h)) end
local function race(h) local r=df.creature_raw.find(h.race) return r and r.name[0] or '?' end
local function sexw(h) return h.sex==0 and 'female' or (h.sex==1 and 'male' or 'unknown') end
local function sitename(id) local s=df.world_site.find(id) return s and U(dfhack.translation.translateName(s.name,true)) or nil end
local cur=dfhack.world.getCurrentSite()
local o={unit_id=u.id, hf_id=hf and hf.id or -1, name=hname(u), race=dfhack.units.getRaceReadableName(u),
  sex=dfhack.units.isFemale(u) and 'female' or (dfhack.units.isMale(u) and 'male' or 'unknown'),
  age=math.floor(dfhack.units.getAge(u)), profession=dfhack.units.getProfessionName(u),
  year=df.global.cur_year, site=cur and sitename(cur.id) or nil,
  visitor=adv and hname(adv) or nil, positions={}, facets={}, values={}, dreams={}, gods={},
  family={}, feelings={}, knows_visitor=nil}
pcall(function() for _,p in ipairs(dfhack.units.getNoblePositions(u) or {}) do
  local nm=p.position.name[0] or ''
  if o.sex=='female' and (p.position.name_female[0] or '')~='' then nm=p.position.name_female[0] end
  if o.sex=='male' and (p.position.name_male[0] or '')~='' then nm=p.position.name_male[0] end
  table.insert(o.positions, U(nm)) end end)
local soul=u.status.current_soul
if soul then
  local per=soul.personality
  for i=0,49 do local v=per.traits[i]; if v and (v>=70 or v<=30) then o.facets[df.personality_facet_type[i]]=v end end
  for _,v in ipairs(per.values) do o.values[df.value_type[v.type]]=v.strength end
  for _,d in ipairs(per.dreams) do table.insert(o.dreams,df.goal_type[d.type]) end
  local seen={}
  for _,e in ipairs(per.emotions) do
    local k=e.type..':'..e.thought..':'..e.subthought
    if not seen[k] then seen[k]=1
      local f={emotion=df.emotion_type[e.type], because=df.unit_thought_type[e.thought], strength=e.strength,
               year=e.year}
      local h=e.subthought>=0 and df.historical_figure.find(e.subthought) or nil
      if h and e.thought~=df.unit_thought_type.Syndrome then f.about=hname(h) f.about_hf=h.id end
      table.insert(o.feelings,f)
    end
  end
end
if hf then
  -- kin, and the events DF records about them (one pass over history)
  local kin={}
  local function add(rel,t)
    if kin[t.id] then return end
    local k={rel=rel, who=hname(t), hf=t.id, sex=sexw(t), race=race(t), born=t.born_year,
             died=(t.died_year>=0) and t.died_year or nil, fate={}}
    for _,l in ipairs(t.entity_links) do
      if df.histfig_entity_link_type[l:getType()]=='PRISONER' then
        local e=df.historical_entity.find(l.entity_id)
        if e then table.insert(k.fate,'held prisoner by '..U(dfhack.translation.translateName(e.name,true))) end
      end
    end
    kin[t.id]=k table.insert(o.family,k)
  end
  local parents={}
  for _,l in ipairs(hf.histfig_links) do
    local t=df.historical_figure.find(l.target_hf); local rel=df.histfig_hf_link_type[l:getType()]
    if t then
      if rel=='DEITY' then table.insert(o.gods,hname(t))
      else add(rel,t) if rel=='MOTHER' or rel=='FATHER' then parents[#parents+1]=t end end
    end
  end
  for _,p in ipairs(parents) do for _,l in ipairs(p.histfig_links) do
    if df.histfig_hf_link_type[l:getType()]=='CHILD' and l.target_hf~=hf.id then
      local t=df.historical_figure.find(l.target_hf)
      if t then add('SIBLING (same '..((p.sex==0) and 'mother' or 'father')..')',t) end
    end end end
  local ev=df.global.world.history.events
  for i=0,#ev-1 do local e=ev[i]; local ty=df.history_event_type[e:getType()]
    if ty=='HIST_FIGURE_ABDUCTED' and kin[e.target] then
      local s=df.historical_figure.find(e.snatcher)
      table.insert(kin[e.target].fate,string.format('abducted in year %d from %s by %s, a %s',e.year,
        sitename(e.site) or 'somewhere',s and hname(s) or 'someone',s and race(s) or '?'))
    elseif ty=='HIST_FIGURE_DIED' and kin[e.victim_hf] then
      local s=e.slayer_hf>=0 and df.historical_figure.find(e.slayer_hf) or nil
      table.insert(kin[e.victim_hf].fate,string.format('died in year %d%s%s',e.year,
        s and (' at the hands of '..hname(s)..', a '..race(s)) or '', sitename(e.site) and (' at '..sitename(e.site)) or ''))
    end
  end
  pcall(function()
    for _,r in ipairs(hf.info.relationships.hf_visual) do
      if adv and r.histfig_id==adv.hist_figure_id then
        o.knows_visitor={times_met=r.meet_count}
      end
    end
  end)
end
print(json.encode(o))
