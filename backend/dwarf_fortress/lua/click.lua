-- click.lua X Y: left-click screen tile (X,Y), as a player's mouse click. From df-lab.
local x,y=...; x=tonumber(x); y=tonumber(y)
local g=df.global.gps
g.mouse_x=x; g.mouse_y=y
g.precise_mouse_x=x*g.tile_pixel_x+2; g.precise_mouse_y=y*g.tile_pixel_y+2
require('gui').simulateInput(dfhack.gui.getCurViewscreen(true),'_MOUSE_L')
print("clicked "..x..","..y)
