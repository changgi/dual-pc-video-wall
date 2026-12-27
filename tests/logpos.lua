-- 시험용: 재생 위치를 0.25초마다 실제 시각과 함께 파일에 적는다 (Windows/Linux/macOS 공통)
local file = os.getenv("LOGPOS_FILE"); if not file then return end
local f = io.open(file, "w")

-- os.time() 은 1초 단위라, 초가 바뀌는 순간을 잡아 mpv 의 정밀 시계(mp.get_time)와 맞춘다
local s0 = os.time()
while os.time() == s0 do end
local base, m0 = os.time(), mp.get_time()
local function now() return base + (mp.get_time() - m0) end

mp.add_periodic_timer(0.25, function()
  f:write(string.format("%.3f %.3f %s %s %s\n", now(), mp.get_property_number("time-pos", -1), mp.get_property("pause"),
    mp.get_property("video-out-params/w", "?"), mp.get_property("video-out-params/h", "?"))); f:flush()
end)
local function at(name, fn) local t = tonumber(os.getenv(name) or 0); if t > 0 then mp.add_timeout(t, fn) end end
at("LOGPOS_SEEK", function() mp.commandv("seek", os.getenv("LOGPOS_SEEK_TO") or "20", "absolute") end)
at("LOGPOS_PAUSE", function() mp.set_property("pause", "yes"); mp.add_timeout(4, function() mp.set_property("pause", "no") end) end)
