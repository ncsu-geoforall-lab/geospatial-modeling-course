-- Pandoc filter used by html2qmd.py. Rewrites internal links from a lookup
-- table, lifts the page title out of the body, and renumbers headings so the
-- highest remaining level is 2 (the page title is level 1 in Quarto).

local links = {}
local f = io.open(os.getenv("MIG_LINKS") or "", "r")
if f then
  links = pandoc.json.decode(f:read("a"), false) or {}
  f:close()
end

local take_title = os.getenv("MIG_TAKE_TITLE") == "1"
local title_path = os.getenv("MIG_TITLE")

local function rewrite(target)
  return links[target] or target
end

function Link(el)
  el.target = rewrite(el.target)
  return el
end

function Image(el)
  el.src = rewrite(el.src)
  return el
end

-- A Markdown definition term has to stay on one line.
function DefinitionList(el)
  for _, item in ipairs(el.content) do
    item[1] = pandoc.Inlines(item[1]):walk({
      SoftBreak = function() return pandoc.Space() end,
      LineBreak = function() return pandoc.RawInline("html", "<br>") end,
    })
  end
  return el
end

function Pandoc(doc)
  local blocks = doc.blocks
  if take_title then
    for i, block in ipairs(blocks) do
      if block.t == "Header" then
        local out = io.open(title_path, "w")
        out:write(pandoc.utils.stringify(block.content))
        out:close()
        blocks:remove(i)
        break
      end
    end
  end
  local min = 7
  doc:walk({
    Header = function(h)
      if h.level < min then min = h.level end
    end,
  })
  if min < 7 and min ~= 2 then
    local shift = min - 2
    doc = doc:walk({
      Header = function(h)
        h.level = h.level - shift
        return h
      end,
    })
  end
  return doc
end
