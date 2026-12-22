// AAAI-27 version of Figure 1: larger, unshrunk text so every label prints >= 9pt
// when included at natural size (no scaling) in main.tex.
//   typst compile --root .. fig_threat_aaai.typ figs/fig_threat.pdf
#import "../paper/fig_threat.typ": threat-diagram
#set page(width: auto, height: auto, margin: 4pt, fill: white)
#set text(font: "New Computer Modern")
#threat-diagram(base: 9.5pt, sizes: (hi: 1em, code: 0.95em, mark: 0.95em, sub: 1em, frame: 9.5pt), w: 0.84, split-call: true)
