// Alignment figure (kind "alignment" of figure.js): the rows of an alignment for a
// paper, either letter by letter in blocks, or as an overview (one bar per row
// with its differences marked) for long ones. Letters are drawn in Courier, whose
// letters are all 0.6 of the size wide, so a line is one text and PDF keeps it.
// source: { rows: [{ name, sequence, organism, description }], protein }.

(function () {
  window.makeAlignmentFigure = function (h) {
    const { PT_PER_MM, FONTS, esc, num, runsWidth, runsSVG, markupRuns, speciesRuns } = h;
    const MOST_LETTERS = 60000;  // more than this is drawn as an overview
    const BINS = 600;            // the overview's steps along the page
    const DNA = { A: "#ef6f6f", C: "#8f8ff5", G: "#f2c94c", T: "#74cf74", U: "#74cf74" };  // the viewer's
    const STRONG = { A: "#d94f4f", C: "#4f5fd9", G: "#c49a12", T: "#2f9430", U: "#2f9430" };  // thin marks need darker ones
    const AMINO = {};
    for (const [letters, color] of [["AILMFWV", "#9db8f5"], ["KR", "#f4695f"], ["DE", "#d48ad4"], ["NQST", "#74cf74"],
                                    ["C", "#f3a3a3"], ["G", "#f3b07c"], ["P", "#d8d84a"], ["HY", "#62c2c2"]])
      for (const ch of letters) AMINO[ch] = color;

    const DEFAULTS = {
      page: { width: 174, margin: 4 },  // mm
      font: "Arial", fontSize: 8,       // pt; font: the names'
      style: "auto",                    // letters, overview; auto: letters while they fit
      names: { label: "name", italic: "none" },
      columns: 0,                       // letters per line; 0: as many tens as fit
      range: { from: 1, to: 0 },        // to 0: the end
      colors: "letters",                // letters, differences, shading, none
      reference: "consensus",           // what differences are from: consensus, first
      threshold: 70,                    // % of rows alike to shade a column
      dots: false, consensus: false, ruler: true, numbers: true,
      hidden: [], tipEdits: {},
    };
    const LABELS = { name: "Name", organism: "Organism", "organism name": "Organism and name", description: "Description" };
    const gap = (ch) => ch === "-" || ch === ".";

    function shownRows(s, source) {
      const rows = source.rows.filter((r) => !s.hidden.includes(r.name));
      return rows.length ? rows : source.rows;  // (every row hidden: all of them)
    }
    function range(s, source) {
      const from = Math.min(Math.max(1, s.range.from || 1), source.columns);
      const to = Math.max(from, Math.min(s.range.to || source.columns, source.columns));
      return [from - 1, to];  // [first, end)
    }
    const styleOf = (s, source) => {
      const [first, end] = range(s, source), letters = (end - first) * shownRows(s, source).length;
      if (letters > MOST_LETTERS) return "overview";
      return s.style !== "auto" ? s.style : letters > 12000 ? "overview" : "letters";
    };

    // Each column's commonest letter and how many of the rows have it (gaps count as rows)
    function consensusOf(rows, first, end) {
      const letters = [], shares = [];
      for (let c = first; c < end; c++) {
        const counts = {};
        let best = "-", most = 0;
        for (const r of rows) {
          const ch = r.sequence[c];
          if (gap(ch)) continue;
          counts[ch] = (counts[ch] || 0) + 1;
          if (counts[ch] > most) { most = counts[ch]; best = ch; }
        }
        letters.push(best); shares.push(most / rows.length);
      }
      return { letters, shares };
    }

    // Runs of neighbours with the same value: [value, start, end)
    function runsOf(values) {
      const out = [];
      values.forEach((v, i) => {
        const last = out[out.length - 1];
        if (last && last[0] === v) last[2] = i + 1; else out.push([v, i, i + 1]);
      });
      return out;
    }

    function nameRuns(s, row, lookup) {
      const edit = s.tipEdits[row.name] || {}, italic = edit.italic || s.names.italic, words = row.name.replace(/_/g, " ");
      if (edit.text) return markupRuns(edit.text, { italic: italic === "all" });
      const known = lookup?.(row.name) || {}, organism = row.organism || known.organism || "";
      const label = s.names.label;
      const text = label === "organism" ? organism || words : label === "description" ? row.description || words
        : label === "organism name" && organism ? `${organism} ${words}` : words;
      if (italic === "all") return [{ text, italic: true }];
      if (italic !== "organism") return [{ text }];
      return label === "organism name" && organism ? [...speciesRuns(organism), { text: ` ${words}` }] : speciesRuns(text);
    }

    // The background and ink of one letter
    function look(s, source, ch, i, seq, reference, shares) {
      if (gap(ch) || s.colors === "none") return ["", "#000"];
      if (s.colors === "shading") {
        if (ch !== seq.letters[i] || shares[i] * 100 < s.threshold) return ["", "#000"];
        return shares[i] === 1 ? ["#333333", "#fff"] : ["#c9c9c9", "#000"];
      }
      if (s.colors === "differences" && ch === reference[i]) return ["", "#000"];
      return [(source.protein ? AMINO : DNA)[ch] || "#dddddd", "#000"];
    }

    function drawLetters(s, source, rows, sel, lookup) {
      const fs = s.fontSize, cw = fs * 0.6, line = fs * 1.25, small = fs * 0.8, m = s.page.margin * PT_PER_MM;
      const W = s.page.width * PT_PER_MM, [first, end] = range(s, source);
      const labels = rows.map((r) => nameRuns(s, r, lookup));
      const nameW = Math.max(s.consensus ? runsWidth([{ text: "Consensus" }], fs, s.font) : 0, ...labels.map((l) => runsWidth(l, fs, s.font)));
      const x0 = m + nameW + fs * 0.8;
      const numW = s.numbers ? runsWidth([{ text: String(source.columns) }], small, s.font) + fs * 0.6 : 0;
      const fit = Math.max(1, Math.floor((W - m - numW - x0) / cw));
      const per = s.columns || (fit >= 20 ? fit - fit % 10 : fit);
      const seq = consensusOf(rows, first, end);
      const reference = s.reference === "first" ? [...rows[0].sequence.slice(first, end)] : seq.letters;
      const font = (size, family = s.font) => `font-family="${esc(family)}" font-size="${num(size)}"`;
      const letters = (x, y, text, ink) => `<text x="${num(x)}" y="${num(y)}" ${font(fs, "Courier New")} fill="${ink}">${text}</text>`;
      const counts = rows.map((r) => [...r.sequence.slice(0, first)].filter((ch) => !gap(ch)).length);
      const out = [];
      let y = m;
      for (let a = 0; a < end - first; a += per) {
        const b = Math.min(a + per, end - first);
        if (s.ruler) {
          for (let c = a; c < b; c++) {
            const column = first + c + 1, last = c === b - 1;
            if (column % 10) continue;
            const x = x0 + (c - a + 0.5) * cw;
            out.push(`<text x="${num(x)}" y="${num(y + small)}" ${font(small)} text-anchor="${last ? "end" : "middle"}" fill="#444">${column}</text>`,
              `<line x1="${num(x)}" y1="${num(y + small * 1.2)}" x2="${num(x)}" y2="${num(y + small * 1.55)}" stroke="#444" stroke-width="0.4"/>`);
          }
          y += small * 1.75;
        }
        rows.forEach((r, k) => {
          const text = r.sequence.slice(first + a, first + b), base = y + fs * 0.92;
          const looks = [...text].map((ch, i) => look(s, source, ch, a + i, seq, reference, seq.shares));
          for (const [color, from, to] of runsOf(looks.map((l) => l[0])))
            if (color) out.push(`<rect x="${num(x0 + from * cw)}" y="${num(y)}" width="${num((to - from) * cw)}" height="${num(line)}" fill="${color}"/>`);
          // spaces at a run's start would be dropped by SVG, so each run is placed on its own
          const drawn = [...text].map((ch, i) => (s.dots && k && !gap(ch) && ch === rows[0].sequence[first + a + i] ? "." : gap(ch) ? "-" : ch));
          for (const [ink, from, to] of runsOf(looks.map((l) => l[1]))) out.push(letters(x0 + from * cw, base, esc(drawn.slice(from, to).join("")), ink));
          const marked = sel?.type === "tip" && sel.name === r.name;
          const color = marked ? "#1b7f5c" : s.tipEdits[r.name]?.color || "#000";
          out.push(`<text data-tip="${esc(r.name)}" x="${num(m)}" y="${num(base)}" ${font(fs)} fill="${esc(color)}"${marked ? ' text-decoration="underline"' : ""}>${runsSVG(labels[k])}</text>`);
          counts[k] += [...text].filter((ch) => !gap(ch)).length;
          if (s.numbers) out.push(`<text x="${num(W - m)}" y="${num(base)}" ${font(small)} text-anchor="end" fill="#444">${counts[k]}</text>`);
          y += line;
        });
        if (s.consensus) {  // capitals where every row agrees
          const text = seq.letters.slice(a, b).map((ch, i) => (seq.shares[a + i] === 1 ? ch : seq.shares[a + i] * 100 >= s.threshold ? ch.toLowerCase() : "."));
          y += fs * 0.2;
          out.push(letters(x0, y + fs * 0.92, esc(text.join("")), "#000"),
            `<text x="${num(m)}" y="${num(y + fs * 0.92)}" ${font(fs)} font-weight="bold">Consensus</text>`);
          y += line;
        }
        y += fs;
      }
      return { body: out.join("\n"), width: W, height: y - fs + m };
    }

    function drawOverview(s, source, rows, sel, lookup) {
      const fs = s.fontSize, line = fs * 1.4, small = fs * 0.8, m = s.page.margin * PT_PER_MM;
      const W = s.page.width * PT_PER_MM, [first, end] = range(s, source), n = end - first;
      const labels = rows.map((r) => nameRuns(s, r, lookup));
      const x0 = m + Math.max(...labels.map((l) => runsWidth(l, fs, s.font))) + fs * 0.8, plot = Math.max(20, W - m - x0);
      const font = (size) => `font-family="${esc(s.font)}" font-size="${num(size)}"`;
      const seq = consensusOf(rows, first, end);
      const reference = s.reference === "first" ? [...rows[0].sequence.slice(first, end)] : seq.letters;
      const bins = Math.min(BINS, n), at = (bin) => x0 + (bin / bins) * plot;
      const out = [];
      let y = m;
      if (s.ruler) {
        const DotPlot = window.DotPlot, step = Math.max(1, DotPlot.tickStep(n, Math.max(2, Math.floor(plot / 60))));
        for (let v = Math.ceil((first + 1) / step) * step; v <= end; v += step) {
          const x = x0 + ((v - first - 0.5) / n) * plot;
          out.push(`<text x="${num(x)}" y="${num(y + small)}" ${font(small)} text-anchor="${x > x0 + plot - small * 1.5 ? "end" : "middle"}" fill="#444">${v.toLocaleString("en")}</text>`,
            `<line x1="${num(x)}" y1="${num(y + small * 1.2)}" x2="${num(x)}" y2="${num(y + small * 1.55)}" stroke="#444" stroke-width="0.4"/>`);
        }
        y += small * 2;
      }
      rows.forEach((r, k) => {
        // a step shows a difference in it before its bases, and bases before gaps
        const steps = Array.from({ length: bins }, () => "gap");
        for (let c = 0; c < n; c++) {
          const ch = r.sequence[first + c];
          if (gap(ch)) continue;
          const bin = Math.floor((c * bins) / n);
          if (ch !== reference[c]) steps[bin] = s.colors === "letters" || s.colors === "differences" ? (source.protein ? AMINO : STRONG)[ch] || "#777777" : "#111111";
          else if (steps[bin] === "gap") steps[bin] = "#d4d4d4";
        }
        const top = y + line * 0.15, height = line * 0.7;
        for (const [color, from, to] of runsOf(steps)) {
          const x = at(from), w = at(to) - x;
          if (color === "gap") out.push(`<line x1="${num(x)}" y1="${num(top + height / 2)}" x2="${num(x + w)}" y2="${num(top + height / 2)}" stroke="#999" stroke-width="0.5"/>`);
          else out.push(`<rect x="${num(x)}" y="${num(top)}" width="${num(w)}" height="${num(height)}" fill="${color}"/>`);
        }
        const marked = sel?.type === "tip" && sel.name === r.name;
        out.push(`<text data-tip="${esc(r.name)}" x="${num(m)}" y="${num(top + height / 2 + fs * 0.35)}" ${font(fs)} fill="${esc(marked ? "#1b7f5c" : s.tipEdits[r.name]?.color || "#000")}"${marked ? ' text-decoration="underline"' : ""}>${runsSVG(labels[k])}</text>`);
        y += line;
      });
      return { body: out.join("\n"), width: W, height: y + m };
    }

    const number = (path, label, min, max, step = 1) => ({ path, label, type: "number", min, max, step });

    return {
      defaults: DEFAULTS,
      hint: "Click a row's name to change how it is written or leave the row out",
      prepare(source) {
        const rows = source.rows.map((r) => ({ ...r, sequence: r.sequence.toUpperCase() }));
        const columns = Math.max(0, ...rows.map((r) => r.sequence.length));
        for (const r of rows) r.sequence = r.sequence.padEnd(columns, "-");
        return { rows, columns, protein: source.protein };
      },
      select(el) { return el.dataset.tip !== undefined ? { type: "tip", name: el.dataset.tip } : null; },
      action(name, s, sel) {
        if (name === "singleColumn") s.page.width = 84;
        if (name === "fullWidth") s.page.width = 174;
        if (name === "showAll") s.hidden = [];
        if (name === "hide") { s.hidden.push(sel.name); return null; }
      },
      panel(s, sel, source) {
        const letters = styleOf(s, source) === "letters", [first, end] = range(s, source);
        const tooMany = (end - first) * shownRows(s, source).length > MOST_LETTERS;
        const sections = [
          { title: "Page", fields: [number(["page", "width"], "Width (mm)", 30, 400),
            { type: "button", label: "84 mm", action: "singleColumn" }, { type: "button", label: "174 mm", action: "fullWidth" },
            { path: ["font"], label: "Font of the names", type: "select", options: FONTS.map((f) => [f, f]) },
            number(["fontSize"], "Font size (pt)", 3, 24, 0.5)] },
          { title: "Alignment", fields: [
            { path: ["style"], label: "Show", type: "select", options: [["auto", `Automatic (${letters ? "letters" : "overview"})`], ["letters", "Letters, in blocks"], ["overview", "Overview: one bar per row"]] },
            { type: "note", label: "Too long for letters: choose fewer columns below.", hidden: !tooMany },
            number(["range", "from"], "From column", 1, source.columns), number(["range", "to"], "To column (0 = the end)", 0, source.columns),
            { ...number(["columns"], "Letters per line (0 = as many as fit)", 0, 1000), hidden: !letters },
            { path: ["ruler"], label: "Column numbers above", type: "check" },
            { path: ["numbers"], label: "Each row's position at the right", type: "check", hidden: !letters },
            { path: ["consensus"], label: "Consensus below (capitals: every row)", type: "check", hidden: !letters },
            { path: ["dots"], label: "Dots where a row is as the first", type: "check", hidden: !letters }] },
          { title: "Colours", fields: [
            { path: ["colors"], label: "Colour", type: "select", options: letters
              ? [["letters", source.protein ? "Amino acids" : "Bases"], ["differences", "Only the differences"], ["shading", "Shade conserved columns"], ["none", "None"]]
              : [["letters", "Differences by letter"], ["none", "Differences in black"]] },
            { path: ["reference"], label: "Differences from", type: "select", hidden: letters && s.colors !== "differences",
              options: [["consensus", "The commonest letter"], ["first", "The first row"]] },
            { ...number(["threshold"], "Conserved from (% of the rows)", 1, 100), hidden: !letters || (s.colors !== "shading" && !s.consensus) }] },
          { title: "Names", fields: [
            { path: ["names", "label"], label: "Names", type: "select", options: Object.entries(LABELS) },
            { path: ["names", "italic"], label: "Italic", type: "select", options: [["none", "None"], ["organism", "Species names (genus and epithets, not sp., cf., codes)"], ["all", "All of the name"]] },
            { type: "button", label: `Show the ${s.hidden.length} row${s.hidden.length === 1 ? "" : "s"} left out`, action: "showAll", hidden: !s.hidden.length }] },
        ];
        if (sel?.type === "tip") {
          const base = ["tipEdits", sel.name];
          sections.unshift({ title: `Selected row: ${sel.name}`, selection: true, fields: [
            { path: [...base, "text"], label: "Text (empty: as the other rows; *italic*, **bold**)", type: "text" },
            { path: [...base, "color"], label: "Colour", type: "color" },
            { type: "button", label: "Leave this row out", action: "hide" }] });
        }
        return sections;
      },
      draw(s, source, sel, lookup) {
        const rows = shownRows(s, source);
        return (styleOf(s, source) === "letters" ? drawLetters : drawOverview)(s, source, rows, sel, lookup);
      },
    };
  };
})();
