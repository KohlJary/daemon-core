-- situation.lua: the adventurer's situation as JSON: date, place, self, gear, who is near, DF's recent messages.
-- Read-only. From df-lab's advdump.lua (2026-12-09).
local json=require('json')
local U=dfhack.df2utf
local out={}
out.date=string.format("%d-%d-%d",df.global.cur_year,dfhack.world.ReadCurrentMonth()+1,dfhack.world.ReadCurrentDay())
out.focus=table.concat(dfhack.gui.getFocusStrings(dfhack.gui.getCurViewscreen()),",")
local reps=df.global.world.status.reports
out.recent={}
for i=math.max(0,#reps-8),#reps-1 do table.insert(out.recent,U(reps[i].text)) end
local adv=dfhack.world.getAdventurer()
if not adv then out.me=nil print(json.encode(out)) return end
local function name(u) return U(dfhack.units.getReadableName(u)) end
local site=dfhack.world.getCurrentSite()
out.site=site and U(dfhack.translation.translateName(site.name,true)) or nil
local p=adv.pos
out.me={name=name(adv),pos={p.x,p.y,p.z},profession=dfhack.units.getProfessionName(adv),
  prone=adv.flags1.on_ground and true or false,
  blood=adv.body.blood_count, blood_max=adv.body.blood_max}
out.inventory={}
for _,it in ipairs(adv.inventory) do table.insert(out.inventory, U(dfhack.items.getReadableDescription(it.item))) end
out.nearby={}
for _,u in ipairs(df.global.world.units.active) do
  if u~=adv and dfhack.units.isAlive(u) then
    local d=math.max(math.abs(u.pos.x-p.x),math.abs(u.pos.y-p.y))
    if u.pos.z==p.z and d<=12 then
      table.insert(out.nearby,{name=name(u),race=dfhack.units.getRaceReadableName(u),
        prof=dfhack.units.getProfessionName(u),dx=u.pos.x-p.x,dy=u.pos.y-p.y,
        hostile=dfhack.units.isDanger(u) or false, sentient=u.hist_figure_id>=0})
    end
  end
end
table.sort(out.nearby,function(a,b) return math.abs(a.dx)+math.abs(a.dy)<math.abs(b.dx)+math.abs(b.dy) end)
print(json.encode(out))
