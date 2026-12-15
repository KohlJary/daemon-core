-- path.lua NAME: breadth-first search from the adventurer to a tile next to the first unit whose name contains NAME,
-- over walkable tiles, stairs and ramps. Prints DF movement keys, one per line (NOTARGET / NOPATH if none).
-- Read-only: it plans; the keys are sent separately, one at a time. From df-lab's pilot2.lua.
local pat=...
local adv=dfhack.world.getAdventurer()
if not adv then print("NOTARGET") return end
local tgt
for _,x in ipairs(df.global.world.units.active) do
  if x~=adv and dfhack.units.isAlive(x) and dfhack.df2utf(dfhack.units.getReadableName(x)):find(pat,1,true) then tgt=x break end
end
if not tgt then print("NOTARGET") return end
local function tt(x,y,z) return dfhack.maps.getTileType(x,y,z) end
local function shape(x,y,z) local t=tt(x,y,z); if not t then return nil end; return df.tiletype_shape[df.tiletype.attrs[t].shape] end
local function walk(x,y,z) local t=tt(x,y,z); return t and df.tiletype_shape.attrs[df.tiletype.attrs[t].shape].walkable end
local function up(s) return s=="STAIR_UP" or s=="STAIR_UPDOWN" end
local function down(s) return s=="STAIR_DOWN" or s=="STAIR_UPDOWN" end
local function goal(x,y,z) return z==tgt.pos.z and math.max(math.abs(x-tgt.pos.x),math.abs(y-tgt.pos.y))==1 end
local dirs={{0,-1,"N"},{0,1,"S"},{1,0,"E"},{-1,0,"W"},{-1,-1,"NW"},{1,-1,"NE"},{-1,1,"SW"},{1,1,"SE"}}
local function key(x,y,z) return x..","..y..","..z end
local start={adv.pos.x,adv.pos.y,adv.pos.z}
local prev={[key(table.unpack(start))]=false}; local q={start}; local head=1; local found
while head<=#q do
  local c=q[head]; head=head+1
  local x,y,z=c[1],c[2],c[3]
  if goal(x,y,z) then found=c break end
  local s=shape(x,y,z)
  local nb={}
  for _,d in ipairs(dirs) do
    nb[#nb+1]={x+d[1],y+d[2],z,"A_MOVE_"..d[3]}
    if s=="RAMP" then nb[#nb+1]={x+d[1],y+d[2],z+1,"A_MOVE_"..d[3]} end
    if shape(x+d[1],y+d[2],z-1)=="RAMP" then nb[#nb+1]={x+d[1],y+d[2],z-1,"A_MOVE_"..d[3]} end
  end
  if up(s) and down(shape(x,y,z+1)) then nb[#nb+1]={x,y,z+1,"A_MOVE_UP"} end
  if down(s) and up(shape(x,y,z-1)) then nb[#nb+1]={x,y,z-1,"A_MOVE_DOWN"} end
  for _,n in ipairs(nb) do local k=key(n[1],n[2],n[3]); if prev[k]==nil and walk(n[1],n[2],n[3]) and #q<400000 then prev[k]={x,y,z,n[4]}; q[#q+1]={n[1],n[2],n[3]} end end
end
if not found then print("NOPATH") return end
local keys={}; local c=found
while true do local p=prev[key(table.unpack(c))]; if not p then break end; table.insert(keys,1,p[4]); c={p[1],p[2],p[3]} end
for _,k in ipairs(keys) do print(k) end
