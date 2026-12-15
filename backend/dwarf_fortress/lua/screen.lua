-- screen.lua: the screen as text, one line per row (blank rows dropped), and DF's focus strings.
-- Read-only. From df-lab (2026-12-09).
local w,h=dfhack.screen.getWindowSize()
local s=dfhack.gui.getCurViewscreen()
print("FOCUS "..table.concat(dfhack.gui.getFocusStrings(s),","))
for y=0,h-1 do
  local t={}
  for x=0,w-1 do local p=dfhack.screen.readTile(x,y); local c=p and p.ch or 32; t[#t+1]=(c>=32 and c<127) and string.char(c) or " " end
  local line=table.concat(t):gsub("%s+$","")
  if #line>0 then print(string.format("%2d %s",y,line)) end
end
