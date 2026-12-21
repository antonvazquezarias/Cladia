// ── The Restriction tab of the side panel ───────────────────────────────────
// Where restriction enzymes cut the DNA sequence shown, as it is edited (saved or
// not; enzymes.py). Ticked enzymes are marked in the viewer and digested together
// for the fragment lengths. Loaded before app-panel.js, which lists the tab.

const rs = { stamp: "", item: null, enzymes: [], ticked: new Set(), step: {}, request: 0, timer: 0 };

function enzymesShown() {
  return seqShown?.mode === "single" && !!seqShown.doc && !seqShown.doc.data.protein && !seqShown.mapping && !seqShown.graph
    && !$("seqview").classList.contains("inactive");
}

// Called whenever the panel is drawn or the sequence may have changed
function renderEnzymes() {
  if (!enzymesShown()) return;
  const doc = seqShown.doc, item = seqShown.items[0].id, every = $("rs-set").value === "all";
  if (rs.item !== item) { rs.item = item; rs.ticked.clear(); }
  const now = `${item}|${every}|${doc.circular}|${doc.sequence}`;
  if (rs.stamp === now) return drawEnzymes();
  rs.enzymes = [];  // (the old cuts no longer hold)
  drawEnzymes();
  $("rs-status").textContent = "Looking for sites…";
  const request = ++rs.request;
  clearTimeout(rs.timer);
  rs.timer = setTimeout(async () => {
    try {
      const found = await api("POST", "/api/restriction", { sequence: doc.sequence, circular: !!doc.circular, every });
      if (request !== rs.request) return;
      Object.assign(rs, { stamp: now, enzymes: found, step: {} });
      drawEnzymes();
    } catch (e) { if (request === rs.request) $("rs-status").textContent = e.message; }
  }, 400);
}

function enzymesFiltered() {
  const text = $("rs-filter").value.trim().toLowerCase(), want = $("rs-cuts").value;
  return rs.enzymes.filter((e) => e.name.toLowerCase().includes(text)
    && (want === "any" ? e.count > 0 : want === "0" ? e.count === 0 : want === "few" ? e.count > 0 && e.count <= 3 : e.count === Number(want)));
}

function drawEnzymes() {
  const shown = enzymesFiltered(), body = $("rs-rows");
  body.replaceChildren(...shown.map((e) => {
    const row = document.createElement("tr"), tick = document.createElement("input");
    tick.type = "checkbox";
    tick.checked = rs.ticked.has(e.name);
    tick.disabled = !e.cuts.length;
    tick.setAttribute("aria-label", `Mark ${e.name} in the viewer`);
    tick.onclick = (event) => event.stopPropagation();
    tick.onchange = () => { rs.ticked[tick.checked ? "add" : "delete"](e.name); markEnzymes(); };
    const where = e.cuts.slice(0, 6).map((c) => c.toLocaleString()).join(", ") + (e.cuts.length > 6 ? "…" : "");
    for (const content of [tick, e.name, e.site, e.ends, e.count.toLocaleString(), where]) {
      const cell = document.createElement("td");
      cell.append(content);
      row.append(cell);
    }
    if (e.cuts.length) {
      row.className = "link";
      row.title = "Click to go to its next site";
      row.onclick = () => nextCut(e);
    }
    return row;
  }));
  $("rs-status").textContent = rs.enzymes.length ? `${shown.length} of ${rs.enzymes.length} enzymes` : "";
  markEnzymes();
}

// The two bases each side of the cut, selected; again: the next site
function nextCut(e) {
  const k = rs.step[e.name] = ((rs.step[e.name] ?? -1) + 1) % e.cuts.length, n = seqShown.doc.sequence.length, cut = e.cuts[k];
  if (!rs.ticked.has(e.name)) { rs.ticked.add(e.name); drawEnzymes(); }
  seqView.select(cut - 1, Math.min(cut, n - 1), 0, 0);
  if (seqView.circularMap) seqView.rotateTo(cut); else seqView.centerOn(cut);
  seqView.draw();
}

// Ticked enzymes in the viewer, and the lengths of what they leave together
function markEnzymes() {
  if (!seqView || !enzymesShown()) return;
  const chosen = rs.enzymes.filter((e) => rs.ticked.has(e.name) && e.cuts.length);
  seqView.cutSites = chosen.flatMap((e) => e.cuts.map((at) => ({ at, name: e.name }))).sort((a, b) => a.at - b.at);
  seqView.draw();
  const lengths = digest([...new Set(seqView.cutSites.map((c) => c.at))], seqShown.doc.sequence.length, seqShown.doc.circular);
  $("rs-digest").hidden = !chosen.length;
  $("rs-digest").textContent = `${chosen.map((e) => e.name).join(" + ")}: ${lengths.length} fragment${lengths.length === 1 ? "" : "s"} · ` +
    lengths.slice(0, 40).map((n) => n.toLocaleString()).join(", ") + (lengths.length > 40 ? "…" : "") + " bp";
}

// Fragment lengths, longest first; cuts: sorted, the 1-based base before each
function digest(cuts, length, circular) {
  if (!cuts.length) return [length];
  const inner = cuts.slice(1).map((c, i) => c - cuts[i]);
  const ends = circular ? [length - cuts[cuts.length - 1] + cuts[0]] : [cuts[0], length - cuts[cuts.length - 1]];
  return [...inner, ...ends].filter((n) => n > 0).sort((a, b) => b - a);
}

$("rs-filter").oninput = drawEnzymes;
$("rs-cuts").onchange = drawEnzymes;
$("rs-set").onchange = renderEnzymes;
$("rs-clear").onclick = () => { rs.ticked.clear(); drawEnzymes(); };
$("rs-copy").onclick = async () => {
  const rows = enzymesFiltered().map((e) => [e.name, e.site, e.ends, e.count, e.cuts.join(", ")].join("\t"));
  try {
    await navigator.clipboard.writeText(["Enzyme\tSite\tEnds\tCuts\tPositions", ...rows].join("\n"));
    toast(`${rows.length} enzymes copied`);
  } catch (e) { toast("Couldn't copy the table", true); }
};
