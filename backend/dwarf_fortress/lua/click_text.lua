-- click_text.lua LABEL: left-click the first place LABEL appears on screen (exact substring). From df-lab.
local label=...
local w,h=dfhack.screen.getWindowSize()
for y=0,h-1 do
  local t={} for x=0,w-1 do local p=dfhack.screen.readTile(x,y); local c=p and p.ch or 32; t[#t+1]=(c>=32 and c<127) and string.char(c) or " " end
  local i=table.concat(t):find(label,1,true)
  if i then
    local x=i-1+math.floor(#label/2)
    local g=df.global.gps
    g.mouse_x=x; g.mouse_y=y
    g.precise_mouse_x=x*g.tile_pixel_x+2; g.precise_mouse_y=y*g.tile_pixel_y+2
    require('gui').simulateInput(dfhack.gui.getCurViewscreen(true),'_MOUSE_L')
    print("clicked '"..label.."' at "..x..","..y) return
  end
end
print("NOT FOUND: "..label)
