(() => {
  const titleOption = document.createElement("label");
  const includeTitle = document.createElement("input");
  includeTitle.type = "checkbox";
  titleOption.append(includeTitle, " Include title in PNG");
  titleOption.style.marginLeft = "12px";
  const bar = document.querySelector("header, #trials");
  if (bar) bar.append(titleOption);
  else document.body.prepend(titleOption);

  function addExport(plot) {
    const controls = document.createElement("div");
    controls.style.cssText = "display:flex;justify-content:flex-end;gap:8px;padding:4px 0";
    plot.before(controls);
    if (plot.layout.xaxis2 && plot.layout.yaxis2) {
      const wrap = document.createElement("button");
      wrap.type = "button";
      wrap.textContent = "Toggle legend wrapping";
      wrap.onclick = () => {
        const horizontal = plot.layout.legend.orientation !== "h";
        Plotly.relayout(plot, {
          "legend.orientation": horizontal ? "h" : "v",
          "legend.entrywidthmode": "pixels",
          "legend.entrywidth": horizontal ? 130 : 0
        });
      };
      controls.append(wrap);
    }

    const button = document.createElement("button");
    button.type = "button";
    button.textContent = "Export PNG";
    controls.append(button);
    button.onclick = async () => {
      button.disabled = true;
      try {
        const layout = JSON.parse(JSON.stringify(plot.layout));
        const title = layout.title?.text || "plot";
        const bounds = plot.getBoundingClientRect();
        let height = Math.round(bounds.height);
        if (!includeTitle.checked) {
          layout.title = { ...layout.title, text: "" };
          const current = plot._fullLayout._size;
          const legend = plot.querySelector(".infolayer .legend")?.getBoundingClientRect();
          const above = legend ? current.t - (legend.top - bounds.top) : 0;
          const below = legend ? legend.bottom - (bounds.bottom - current.b) : 0;
          const top = Math.ceil(Math.max(14, above + 8));
          const bottom = Math.ceil(Math.max(48, below + 8));
          height = Math.max(120, height - current.t - current.b + top + bottom);
          layout.margin = { ...layout.margin, t: top, b: bottom };
          for (const key of Object.keys(layout)) {
            if (/^[xy]axis\d*$/.test(key)) layout[key].automargin = true;
          }
        }
        // Export the current trace visibility and the current native legend coordinates.
        await Plotly.downloadImage({ data: plot.data, layout }, {
          format: "png", scale: 2,
          width: Math.round(bounds.width), height,
          filename: title.replace(/[^a-zA-Z0-9_-]+/g, "_").replace(/^_+|_+$/g, "")
        });
      } catch (error) {
        console.error(error);
        alert("PNG export failed: " + error.message);
      } finally {
        button.disabled = false;
      }
    };
  }

  const plots = [...document.querySelectorAll(".js-plotly-plot")]
    .filter(plot => plot.layout && plot.data);
  for (const plot of plots) addExport(plot);

  const powerBar = document.getElementById("power-trials");
  if (powerBar && plots.length) {
    for (const trace of [...plots[0].data].reverse()) {
      const label = document.createElement("label");
      const check = document.createElement("input");
      check.type = "checkbox";
      check.checked = true;
      check.onchange = () => {
        for (const plot of plots) {
          const i = plot.data.findIndex(t => t.meta === trace.meta);
          if (i >= 0) Plotly.restyle(plot, {visible:check.checked}, [i]);
        }
      };
      label.append(check, " " + trace.name + " ");
      powerBar.prepend(label);
    }
  }

  // Keep the original chart nodes in place for the trial and year controls.
  if (plots.length > 1) {
    const jump = document.createElement("select");
    jump.setAttribute("aria-label", "Jump to plot");
    jump.style.cssText = "margin:6px 12px;max-width: min(420px,85vw);padding:4px";
    jump.add(new Option("Jump to plot…", ""));
    const groups = new Map();
    plots.forEach((plot, i) => {
      const title = (plot.layout.title?.text || "Plot " + (i + 1))
        .replace(/<[^>]+>/g, " ").trim();
      const group = /boat ramp|accessibility/i.test(title) ? "Boat ramps"
        : /storage/i.test(title) ? "Storage"
        : /elevation|pool level/i.test(title) ? "Elevation"
        : /volume/i.test(title) ? "Volume"
        : /generation/i.test(title) ? "Generation"
        : /release|outflow|RO use/i.test(title) ? "Releases"
        : /inflow/i.test(title) ? "Inflow" : "Other plots";
      if (!groups.has(group)) {
        const section = document.createElement("optgroup");
        section.label = group;
        jump.append(section);
        groups.set(group, section);
      }
      groups.get(group).append(new Option(title, String(i)));
    });
    jump.onchange = () => {
      if (jump.value !== "") {
        plots[Number(jump.value)].scrollIntoView({block:"center"});
        jump.value = "";
      }
    };
    titleOption.after(jump);
  }
})();
