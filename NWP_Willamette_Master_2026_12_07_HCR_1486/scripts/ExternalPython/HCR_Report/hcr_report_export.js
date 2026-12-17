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
        if (!includeTitle.checked) layout.title = { ...layout.title, text: "" };
        // Export the current trace visibility and the current native legend coordinates.
        await Plotly.downloadImage({ data: plot.data, layout }, {
          format: "png", scale: 2,
          width: Math.round(plot.getBoundingClientRect().width),
          height: Math.round(plot.getBoundingClientRect().height),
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
