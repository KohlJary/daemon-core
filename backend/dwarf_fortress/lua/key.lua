-- key.lua KEY [KEY ...]: send DF interface keys, as a player's keypresses.
-- Movement (A_*) goes to the main adventure screen; everything else to the top screen. From df-lab.
local gui=require('gui')
local adv=dfhack.gui.getViewscreenByType(df.viewscreen_dungeonmodest,0)
for _,k in ipairs({...}) do
  if not df.interface_key[k] then print("UNKNOWN KEY "..k) return end
  local scr=(k:find('^A_') and adv) or dfhack.gui.getCurViewscreen(true)
  gui.simulateInput(scr, k)
end
print("OK")
