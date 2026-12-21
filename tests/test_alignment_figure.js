// The alignment figure (no browser): blocks of letters, colours, ranges, rows left out, the overview.
const assert = require("node:assert/strict"), fs = require("node:fs"), vm = require("node:vm");
const sandbox = { window: {}, document: { createElement: () => ({ getContext: () => ({ measureText: t => ({ width: t.length * 3 }) }) }) } };
for (const file of ["seqedit.js", "dotplot.js", "figure-genome.js", "figure-dotplot.js", "figure-alignment.js", "figure.js"])
  vm.runInNewContext(fs.readFileSync(`cladia/static/${file}`, "utf8"), sandbox);
const kind = sandbox.window.FigureEditor.kinds.alignment;
const settings = (change = {}) => ({ ...JSON.parse(JSON.stringify(kind.defaults)), ...change });
const source = kind.prepare({ rows: [{ name: "a", sequence: "acgt".repeat(30) }, { name: "b", sequence: "ACGT".repeat(29) + "AC-A" }, { name: "c<", sequence: "ACGT".repeat(29) }] });
const letters = (body) => [...body.matchAll(/font-family="Courier New"[^>]*>([^<]*)</g)].map((m) => m[1]);

assert.equal(source.columns, 120);
assert.equal(source.rows[2].sequence.slice(-4), "----");  // a short row ends in gaps

let d = kind.draw(settings({ columns: 50 }), source);
assert.equal(letters(d.body).filter((t) => t.length === 50).length, 6);  // two full lines of the three rows
assert.equal(letters(d.body).join("").length, 360);
assert.match(d.body, /data-tip="c&lt;"/);
assert.match(d.body, />119</);  // b's last position: its gap isn't counted

d = kind.draw(settings({ range: { from: 117, to: 120 }, colors: "differences" }), source);
assert.deepEqual(letters(d.body), ["ACGT", "AC-A", "----"]);
assert.equal((d.body.match(/<rect/g) || []).length, 1);  // only b's A, where a has the commonest T

d = kind.draw(settings({ range: { from: 117, to: 120 }, dots: true, hidden: ["c<"], colors: "none" }), source);
assert.deepEqual(letters(d.body), ["ACGT", "..-A"]);
d = kind.draw(settings({ range: { from: 1, to: 4 }, colors: "shading", consensus: true }), source);
assert.match(d.body, /fill="#333333"/);
assert.equal(letters(d.body).at(-1), "ACGT");

d = kind.draw(settings({ style: "overview" }), source);
assert.equal(letters(d.body).length, 0);
assert.match(d.body, /fill="#d94f4f"/);  // b's A
const long = kind.prepare({ rows: [{ name: "x", sequence: "A".repeat(40000) }, { name: "y", sequence: "A".repeat(40000) }] });
assert.equal(letters(kind.draw(settings({ style: "letters" }), long).body).length, 0);  // too many letters: the overview
assert.ok(kind.panel(settings({ style: "letters" }), null, long).some((s) => s.fields.some((f) => f.type === "note" && !f.hidden)));
console.log("alignment figure ok");
