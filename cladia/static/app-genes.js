// ── Extract genes and Translate to protein ────────────────────────────────
// Two dialogs of the list's right-click menu. Extract genes: tick genes annotated
// in the sequences selected; each becomes a list with that gene from every one
// (genes.py), to align and build a tree. Translate: CDSs, whole sequences or a
// codon alignment as protein items. Loaded after app-destinations.js.

const gx = { ids: [], sequences: 0, genes: [], ticked: new Set() };
const gxKey = (g) => `${g.type}|${g.name}`;

const nucleotideItems = (chosen) => chosen.length > 0 && chosen.every((x) => ["sequence", "list"].includes(x.kind) && !x.protein && !x.missing);

async function openExtractGenes(ids = [...selected]) {
  const dialog = $("genes-dialog"), form = dialog.querySelector("form");
  Object.assign(gx, { ids, sequences: 0, genes: [], ticked: new Set() });
  form.filter.value = "";
  form.protein.checked = false;
  form.querySelector(".error").hidden = true;
  $("genes-about").textContent = "Reading the annotations…";
  renderGenes();
  dialog.showModal();
  try {
    const found = await api("POST", "/api/genes", { ids });
    if (gx.ids !== ids) return;
    Object.assign(gx, found);
    const type = [...form.type.options].find((o) => found.genes.some((g) => g.type === o.value));
    if (type) form.type.value = type.value;
    $("genes-about").textContent = !found.genes.length ? "These sequences have no annotated genes. Annotate them first."
      : "Each gene ticked becomes a list with one record per sequence, named as the sequence.";
    renderGenes();
  } catch (e) { $("genes-about").textContent = ""; showGenesError(e.message); }
}

function showGenesError(message) {
  const error = $("genes-dialog").querySelector(".error");
  error.textContent = message;
  error.hidden = false;
}

function genesShown() {
  const form = $("genes-dialog").querySelector("form"), text = form.filter.value.trim().toLowerCase();
  return gx.genes.filter((g) => g.type === form.type.value && g.name.toLowerCase().includes(text));
}

function renderGenes() {
  const form = $("genes-dialog").querySelector("form"), box = $("genes-list"), shown = genesShown();
  box.replaceChildren(...shown.map((g) => {
    const row = document.createElement("label");
    row.className = "check";
    const tick = document.createElement("input");
    tick.type = "checkbox";
    tick.checked = gx.ticked.has(gxKey(g));
    tick.onchange = () => { gx.ticked[tick.checked ? "add" : "delete"](gxKey(g)); renderGenesFoot(); };
    const name = document.createElement("span"), count = document.createElement("span");
    name.textContent = g.name;
    count.className = "muted";
    count.textContent = gx.sequences === 1 ? (g.copies > 1 ? `${g.copies} copies` : "")
      : `in ${g.sequences} of ${gx.sequences}${g.copies > g.sequences ? ` · ${g.copies} copies` : ""}`;
    row.append(tick, name, count);
    return row;
  }));
  if (gx.genes.length && !shown.length) box.textContent = "No gene like that";
  form.protein.closest("label").hidden = form.type.value !== "CDS";
  renderGenesFoot();
}

function renderGenesFoot() {
  const type = $("genes-dialog").querySelector("form").type.value;
  const n = [...gx.ticked].filter((k) => k.startsWith(`${type}|`)).length;
  $("genes-run").disabled = !n;
  $("genes-run").textContent = n > 1 ? `Extract ${n} genes` : "Extract";
  const shown = genesShown();
  $("genes-all").disabled = !shown.length;
  $("genes-all").textContent = shown.length && shown.every((g) => gx.ticked.has(gxKey(g))) ? "Untick all" : "Tick all";
}

async function runExtractGenes(event) {
  if (event.submitter?.value !== "run") return;
  event.preventDefault();
  const dialog = $("genes-dialog"), form = dialog.querySelector("form"), type = form.type.value;
  const genes = gx.genes.filter((g) => g.type === type && gx.ticked.has(gxKey(g))).map(({ type, name }) => ({ type, name }));
  $("genes-run").disabled = true;
  try {
    const folder = await chooseResultFolder(gx.ids.map(itemById));
    if (folder === undefined) return renderGenesFoot();
    const { lists } = await api("POST", "/api/genes/extract", { ids: gx.ids, genes, folder, protein: type === "CDS" && form.protein.checked });
    dialog.close();
    await loadList();
    openItem(lists[0].id);
    const one = lists[0], without = one.missing.length;
    toast(lists.length > 1 ? `${lists.length} genes extracted, each in its own item`
      : `“${one.name}”: ${one.count} sequence${one.count === 1 ? "" : "s"}` +
        (without ? `. Not annotated in ${one.missing.slice(0, 4).join(", ")}${without > 4 ? ` and ${without - 4} more` : ""}` : ""));
  } catch (e) { showGenesError(e.message); renderGenesFoot(); }
}

// ── Translate ──────────────────────────────────────────────────────────────
let translateIds = [];

function openTranslate(ids = [...selected]) {
  const chosen = ids.map(itemById).filter(Boolean), alignment = chosen[0]?.kind === "alignment";
  const dialog = $("translate-dialog"), form = dialog.querySelector("form");
  translateIds = ids;
  form.querySelector(".error").hidden = true;
  $("translate-about").textContent = alignment ? "Every three columns become one amino acid, so the rows stay aligned. The first column must start a codon, or choose another frame."
    : "The proteins are saved as a new item.";
  form.what.closest("label").hidden = alignment;
  form.what.value = chosen.some((x) => x.kind === "list" || x.features) ? "cds" : "whole";
  for (const option of form.frame.options) option.hidden = option.disabled = alignment && Number(option.value) < 0;
  form.frame.value = "1";
  form.code.replaceChildren(new Option("Each sequence's own", ""), ...geneticCodes.map((c) => new Option(`${c.id} · ${c.name}`, c.id)));
  form.code.value = ids.length === 1 && codeChoices[ids[0]] ? codeChoices[ids[0]] : "";  // the one picked for it in Show ▾
  renderTranslate();
  dialog.showModal();
}

function renderTranslate() {
  const form = $("translate-dialog").querySelector("form");
  form.frame.closest("label").hidden = !form.what.closest("label").hidden && form.what.value === "cds";
}

async function runTranslate(event) {
  if (event.submitter?.value !== "run") return;
  event.preventDefault();
  const dialog = $("translate-dialog"), form = dialog.querySelector("form"), error = form.querySelector(".error");
  const button = event.submitter;
  button.disabled = true;
  try {
    const folder = await chooseResultFolder(translateIds.map(itemById));
    if (folder === undefined) return;
    const made = await api("POST", "/api/translate", { ids: translateIds, what: form.what.value, frame: Number(form.frame.value),
      code: Number(form.code.value) || null, folder });
    dialog.close();
    await loadList();
    openItem(made.id);
    const codes = `genetic code ${made.codes.join(", ")}`;
    toast(made.stops ? `${made.stops} of ${made.count} have a stop codon inside (${codes}): check the reading frame and the code`
      : `${made.count} protein${made.count === 1 ? "" : "s"}, ${codes}`, !!made.stops);
  } catch (e) { error.textContent = e.message; error.hidden = false; } finally { button.disabled = false; }
}

$("genes-dialog").querySelector("form").addEventListener("submit", runExtractGenes);
$("genes-dialog").querySelector("form").filter.oninput = renderGenes;
$("genes-dialog").querySelector("form").type.onchange = renderGenes;
$("genes-all").onclick = () => {
  const shown = genesShown(), all = shown.every((g) => gx.ticked.has(gxKey(g)));
  for (const g of shown) gx.ticked[all ? "delete" : "add"](gxKey(g));
  renderGenes();
};
$("translate-dialog").querySelector("form").addEventListener("submit", runTranslate);
$("translate-dialog").querySelector("form").what.onchange = renderTranslate;
