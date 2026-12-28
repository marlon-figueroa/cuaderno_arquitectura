-- Parte tokens largos de \texttt para que no desborden celdas ni márgenes.

local function unescape_detokenized(s)
  s = s:gsub("\\textbackslash%s*{%s*}", "\\")
  s = s:gsub("\\textquotesingle%s*{%s*}", "'")
  s = s:gsub("\\textquotedbl%s*{%s*}", '"')
  s = s:gsub("\\textgreater%s*{%s*}", ">")
  s = s:gsub("\\textless%s*{%s*}", "<")
  s = s:gsub("\\textbar%s*{%s*}", "|")
  s = s:gsub("\\textasciitilde%s*{%s*}", "~")
  s = s:gsub("\\textasciicircum%s*{%s*}", "^")
  s = s:gsub("\\ ", " ")
  s = s:gsub("\\([_&%%#$%%{}])", "%1")
  s = s:gsub("\\~%{%}", "~")
  s = s:gsub("\\%^%{%}", "^")
  return s
end

local escape_map = {
  ["\\"] = "\\textbackslash{}",
  ["{"] = "\\{",
  ["}"] = "\\}",
  ["$"] = "\\$",
  ["&"] = "\\&",
  ["#"] = "\\#",
  ["^"] = "\\^{}",
  ["_"] = "\\_",
  ["~"] = "\\~{}",
  ["%"] = "\\%",
}

local break_after = {
  ["."] = true,
  ["_"] = true,
  ["/"] = true,
  ["="] = true,
  ["&"] = true,
  ["?"] = true,
  ["%"] = true,
  ["-"] = true,
  [" "] = true,
}

function cuaderno_wrap_tt(detokenized)
  local s = unescape_detokenized(detokenized or "")
  local out = {}
  local run = 0
  for i = 1, #s do
    local c = s:sub(i, i)
    out[#out + 1] = escape_map[c] or c
    if c:match("%w") then
      run = run + 1
      if run >= 22 then
        out[#out + 1] = "\\allowbreak{}"
        run = 0
      end
    else
      run = 0
      if break_after[c] then
        out[#out + 1] = "\\allowbreak{}"
      end
    end
  end
  tex.sprint(table.concat(out))
end
