// Renders Figure 1 on its own page: typst compile fig_threat_standalone.typ figs/fig_threat.png --ppi 300
#import "fig_threat.typ": threat-figure
#set page(width: auto, height: auto, margin: 10pt, fill: white)
#set text(font: "New Computer Modern")
#threat-figure
