-- house: write DF's map state for the vessels and the arcade (dwarf_fortress/connector.py wait_ready).
-- Called from onMapLoad.init ("house-state map") and onMapUnload.init ("house-state none").
local state = ({...})[1] or (dfhack.isMapLoaded() and "map" or "none")
local path = dfhack.getDFPath() .. "/house-state.txt"
local f = assert(io.open(path, "w"))
f:write(state .. " " .. os.time() .. "\n")
f:close()
print("house-state: " .. state)
