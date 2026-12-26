-- 시험용: 재생 위치를 0.25초마다 실제 시각과 함께 파일에 적는다 (Linux/macOS 의 date 명령 사용)
local file = os.getenv("LOGPOS_FILE"); if not file then return end
local f = io.open(file, "w")
local function now() local p = io.popen("date +%s.%N"); local s = p:read("*l"); p:close(); return tonumber(s) end
mp.add_periodic_timer(0.25, function()
  f:write(string.format("%.3f %.3f %s %s %s\n", now(), mp.get_property_number("time-pos", -1), mp.get_property("pause"),
    mp.get_property("video-out-params/w", "?"), mp.get_property("video-out-params/h", "?"))); f:flush()
end)
local function at(name, fn) local t = tonumber(os.getenv(name) or 0); if t > 0 then mp.add_timeout(t, fn) end end
at("LOGPOS_SEEK", function() mp.commandv("seek", os.getenv("LOGPOS_SEEK_TO") or "20", "absolute") end)
at("LOGPOS_PAUSE", function() mp.set_property("pause", "yes"); mp.add_timeout(4, function() mp.set_property("pause", "no") end) end)
