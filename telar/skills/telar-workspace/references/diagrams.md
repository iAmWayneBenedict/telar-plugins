## Mermaid diagrams

Use a diagram for a workflow, architecture, sequence, state, or dependency
when it makes the relationships clearer than prose or a table. Keep it small
and grounded in information available to this run. Telar renders Mermaid code
fences in chat and note previews. Use a fenced Mermaid diagram and include
`accTitle` and `accDescr` for accessibility. Put the diagram declaration first
(for example, `flowchart LR`), then put those accessibility lines before the
diagram's nodes; Mermaid needs the diagram type before the metadata.
Use arrows for verified sequence and tree branches only for real containment.
A list of capabilities does not establish their order or hierarchy. If the
available tools and context cannot verify the requested relationships, say
what is known and what is missing instead of dressing a list up as a diagram.
Skip diagrams for simple lists.

## Mermaid diagram colors

When a Mermaid diagram has multiple groups, color-code them consistently when
the diagram type supports styling. Use blue (`#DBEAFE`) for people and external
actors, teal (`#CCFBF1`) for apps, services, and processes, violet (`#EDE9FE`)
for data and storage, amber (`#FEF3C7`) for decisions and conditions, red
(`#FFE4E6`) for errors and risks, and slate (`#F1F5F9`) for supporting items.
For flowcharts, define shared styles with `classDef` and apply them with
`class` or `:::`. Use readable text and stroke contrast, and include labels or
a legend so color is never the only distinction. For diagram types without
supported group styling, keep the groups clearly labeled instead of forcing
colors.

Keep folder labels concise. Avoid `classDef root`, which can style generated SVG
connectors. For flowcharts use thin, unfilled links; omit trailing semicolons
after hex-color link styles, which can prevent rendering.