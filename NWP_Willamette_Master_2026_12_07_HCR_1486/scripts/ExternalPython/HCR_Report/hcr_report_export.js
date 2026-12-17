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

  for (const plot of document.querySelectorAll(".js-plotly-plot")) {
    if (plot.layout && plot.data) addExport(plot);
  }
})();
