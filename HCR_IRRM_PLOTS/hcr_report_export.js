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

// Reorder existing controls so trial selections and chart event handlers survive.
(() => {
  const volumes = window.hcrSalem;
  if (!volumes) return;
  const yearOf = el => {
    for (const text of [el.value, el.textContent]) {
      const match = String(text).trim().match(/^(?:(?:WY|RY|Year)\s*)?((?:19|20)\d{2})$/i);
      if (match) return Number(match[1]);
    }
  };
  function install(container, entries, select) {
    if (entries.length < 2) return;
    const dry = entries.filter(e => Number.isFinite(volumes[e.year]))
      .sort((a,b) => volumes[a.year] - volumes[b.year] || a.year - b.year);
    const ranks = new Map(dry.map((e,i) => [e.year, i+1]));
    const detail = year => ranks.has(year)
      ? " · #" + ranks.get(year) + " · " + Math.round(volumes[year]).toLocaleString("en-US") + " KAF"
      : " · unranked";
    if (!select) {
      Object.assign(container.style, {
        display:"grid", gridTemplateColumns:"repeat(auto-fit, minmax(5.4em, 1fr))",
        gridAutoFlow:"row", gridTemplateRows:"none", gap:"4px", width:"100%",
        minWidth:"0", boxSizing:"border-box", overflow:"auto"
      });
      for (const {node, year} of entries) {
        Object.assign(node.style, {display:"flex", alignItems:"center", gap:"4px",
          width:"auto", margin:"0", whiteSpace:"nowrap", fontVariantNumeric:"tabular-nums"});
        node.title = year + detail(year);
        node.querySelector("input").setAttribute("aria-label", node.title);
      }
    }
    const order = document.createElement("select");
    order.add(new Option("Calendar year", "calendar"));
    order.add(new Option("Driest to wettest", "dry"));
    order.add(new Option("Wettest to driest", "wet"));
    const label = document.createElement("label");
    label.style.cssText = "display:inline-block;margin:6px 12px;font-size:14px";
    label.append("Year order ", order, " · Salem unregulated flow, Feb–Aug");
    const anchor = container.closest("label") || container;
    if (anchor === document.body) anchor.prepend(label);
    else anchor.before(label);
    order.onchange = () => {
      const selected = select && [...select.selectedOptions];
      const sorted = order.value === "calendar" ? entries : [
        ...(order.value === "dry" ? dry : [...dry].reverse()),
        ...entries.filter(e => !ranks.has(e.year))
      ];
      const slots = [...container.children].filter(n => entries.some(e => e.node === n))
        .map(n => n.parentNode.insertBefore(document.createComment("year"), n));
      sorted.forEach(({node, year, caption, original}, i) => {
        if (select) caption.textContent = original + (order.value === "calendar" ? "" : detail(year));
        slots[i].replaceWith(node);
      });
      if (select) for (const option of select.options) option.selected = selected.includes(option);
      container.scrollTop = 0;
    };
  }
  for (const select of document.querySelectorAll("select")) {
    const entries = [...select.children].filter(n => n.tagName === "OPTION" && yearOf(n))
      .map(node => {
        node.value = node.value;
        return {node, year:yearOf(node), caption:node, original:node.textContent};
      });
    install(select, entries, select);
  }
  const lists = new Map();
  for (const box of document.querySelectorAll('input[type="checkbox"]')) {
    const node = box.closest("label");
    if (!node) continue;
    const year = yearOf(box) || yearOf(node);
    if (!year) continue;
    const group = node.parentElement;
    if (!lists.has(group)) lists.set(group, []);
    lists.get(group).push({node, year});
  }
  for (const [group, entries] of lists) {
    if (entries.length < 2) continue;
    install(group, entries);
  }
})();
