-- Turns [r.mapcalc]{.module} into an emphasized link to the tool's GRASS
-- manual page. The manual base URL comes from the `grass-manual-url`
-- metadata key set in _quarto.yml.

local base = "https://grass.osgeo.org/grass-stable/manuals/"

function Meta(meta)
  if meta["grass-manual-url"] then
    base = pandoc.utils.stringify(meta["grass-manual-url"])
  end
end

function Span(el)
  if el.classes:includes("module") then
    local name = pandoc.utils.stringify(el.content)
    local link = pandoc.Link(el.content, base .. name .. ".html")
    el.content = { pandoc.Emph({ link }) }
    return el
  end
end

return {
  { Meta = Meta },
  { Span = Span },
}
