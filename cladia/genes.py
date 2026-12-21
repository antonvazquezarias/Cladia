"""Genes taken out of annotated sequences, and translation to protein.

Extract genes: one gene from many genomes becomes a list with one record per
genome, named as the genome, ready to align and build a tree. Translate: the
CDSs, whole sequences or a codon alignment become protein items.
"""

from collections import Counter
from pathlib import Path

from Bio.Data.CodonTable import TranslationError
from Bio.Seq import Seq, translate as translate_codons
from Bio.SeqFeature import SeqFeature, SimpleLocation
from Bio.SeqRecord import SeqRecord

from . import library
from .genbank import cds_protein, feature_name, genetic_code, is_protein, read_records

TYPES = ("CDS", "rRNA", "tRNA", "gene")


# ── Shared ───────────────────────────────────────────────────────────────

def _sequences(items):
    """(item, record) of the nucleotide sequences chosen, lists opened, each once."""
    seen = set()
    for item in items:
        for child in library.children(item):
            if child["id"] in seen or child.get("missing"):
                continue
            seen.add(child["id"])
            record = library.records(child)[0]
            if not is_protein(record):
                yield child, record


def _gene_name(feature):
    """/gene first: it is the one shared between genomes; else the name the viewer shows."""
    q = feature.qualifiers
    return (q.get("gene") or [feature_name(q, "")])[0].strip()


def _new_record(seq, name, source, description, features=(), protein=False):
    """A record taken from `source`, keeping its organism and source qualifiers."""
    record = SeqRecord(seq, id=name, name=name, description=description)
    record.annotations = {"molecule_type": "protein" if protein else "DNA", "topology": "linear"}
    for key in ("organism", "source", "taxonomy"):
        if source.annotations.get(key):
            record.annotations[key] = source.annotations[key]
    old = next((f for f in source.features if f.type == "source"), None)
    if old is not None:
        record.features.append(SeqFeature(SimpleLocation(0, len(seq), strand=1), type="source", qualifiers=dict(old.qualifiers)))
    record.features += features
    return record


def _unique_names(records):
    """Repeated names get _2, _3...: an alignment needs each row's own."""
    used = set()
    for record in records:
        name = base = "_".join(record.name.split()) or "sequence"
        n = 2
        while name.casefold() in used:
            name, n = f"{base}_{n}", n + 1
        used.add(name.casefold())
        record.id = record.name = name


def _add(records, name):
    """One sequence item, or a list of several."""
    _unique_names(records)
    return library.add_list(records, name) if len(records) > 1 else library.add_sequence(records[0], name)


# ── Extract genes ────────────────────────────────────────────────────────

def survey(items):
    """The genes annotated in the sequences: name, type and how many have it."""
    found, total = {}, 0
    for _, record in _sequences(items):
        total += 1
        here = Counter()
        for f in record.features:
            name = _gene_name(f) if f.type in TYPES else ""
            if name:
                key = (f.type, name.casefold())
                found.setdefault(key, {"type": f.type, "name": name, "sequences": 0, "copies": 0})
                here[key] += 1
        for key, n in here.items():
            found[key]["sequences"] += 1
            found[key]["copies"] += n
    genes = sorted(found.values(), key=lambda g: (TYPES.index(g["type"]), -g["sequences"], g["name"].casefold()))
    return {"sequences": total, "genes": genes}


def _gene_records(item, record, picked, protein):
    """This sequence's copies of one gene, longest first; identical ones once
    (the two copies in an inverted repeat)."""
    kind, key = picked
    copies = {}
    for f in record.features:
        if f.type != kind or _gene_name(f).casefold() != key:
            continue
        seq = f.extract(record.seq)
        if protein:
            seq = Seq(cds_protein(f, record.seq, genetic_code(record)))
        copies.setdefault(str(seq).upper(), (f, seq))
    made = []
    for f, seq in sorted(copies.values(), key=lambda c: -len(c[1])):
        qualifiers = {k: list(v) for k, v in f.qualifiers.items()}
        if protein:
            features = []
        else:
            if kind == "CDS":  # keeps the genetic code its genome had
                qualifiers.setdefault("transl_table", [str(genetic_code(record))])
            features = [SeqFeature(SimpleLocation(0, len(seq), strand=1), type=kind, qualifiers=qualifiers)]
        organism = record.annotations.get("organism", "")
        about = " ".join(x for x in (organism if organism != "." else "", _gene_name(f), "protein" if protein else kind) if x)
        made.append(_new_record(seq, item["name"], record, about, features, protein))
    return made


def extract(items, picks, protein=False):
    """For each pick {type, name}: a list of that gene from every sequence that has
    it. Returns [{id, name, count, missing: [sequence names]}]."""
    wanted = {(p["type"], p["name"].casefold()): p["name"] for p in picks}
    if protein and any(kind != "CDS" for kind, _ in wanted):
        raise ValueError("Only CDSs can be saved as proteins")
    records, missing = {k: [] for k in wanted}, {k: [] for k in wanted}
    for item, record in _sequences(items):
        for key in wanted:
            made = _gene_records(item, record, key, protein)
            records[key] += made
            if not made:
                missing[key].append(item["name"])
    kinds = Counter(name for _, name in wanted)
    result = []
    for key, name in wanted.items():
        if not records[key]:
            continue
        label = name + (f" {key[0]}" if kinds[key[1]] > 1 else "") + (" protein" if protein else "")
        if len(records[key]) == 1:  # one sequence, not a list: named after its genome too
            label = f"{records[key][0].name} {label}"
        result.append({"id": _add(records[key], label), "name": label, "count": len(records[key]), "missing": missing[key]})
    if not result:
        raise ValueError("None of the sequences has these genes any more")
    return result


# ── Translate ────────────────────────────────────────────────────────────

def _codon(codon, code):
    """One amino acid; gaps stay gaps, and a codon with only part of them is X."""
    codon = codon.upper().replace("U", "T").replace(".", "-")
    if codon == "---":
        return "-"
    if "-" in codon or "?" in codon:
        return "X"
    try:
        return str(translate_codons(codon, table=code))
    except TranslationError:
        return "X"


def _translated(seq, frame, code):
    """Codon by codon; frame 1-3, or -1 to -3 on the other strand."""
    seq = Seq(seq).reverse_complement() if frame < 0 else seq
    text, start, known, out = str(seq), abs(frame) - 1, {}, []
    for i in range(start, len(text) - 2, 3):
        codon = text[i:i + 3]
        if codon not in known:
            known[codon] = _codon(codon, code)
        out.append(known[codon])
    return "".join(out)


def _translate_cds(chosen, code):
    records, codes = [], set()
    for item, record in chosen:
        cds = [f for f in record.features if f.type == "CDS"]
        table = code or genetic_code(record)
        for f in cds:
            used = f
            if code:  # the one picked wins over the CDS's own
                used = SeqFeature(f.location, type="CDS", qualifiers={**f.qualifiers, "transl_table": [str(code)]})
            codes.add(int((used.qualifiers.get("transl_table") or [table])[0]))
            # a gene's own sequence keeps its name; a genome's proteins take their genes'
            gene = _gene_name(f) or "CDS"
            name = item["name"] if len(cds) == 1 else gene if len(chosen) == 1 else f"{gene}_{item['name']}"
            records.append(_new_record(Seq(cds_protein(used, record.seq, table)), name, record,
                                       " ".join(x for x in (record.annotations.get("organism", "").strip("."), gene) if x), protein=True))
    if not records:
        raise ValueError("These sequences have no CDS; translate the whole sequence instead")
    return records, codes


def translate(items, what="cds", frame=1, code=None):
    """Protein items from sequences (what: "cds" or "whole") or from one alignment.
    code: a genetic code for all, or None for each sequence's own.
    Returns {id, name, count, codes, stops: how many have a stop inside}."""
    if len(items) == 1 and items[0]["kind"] == "alignment":
        return _translate_alignment(items[0], frame, code)
    chosen = list(_sequences(items))
    if not chosen:
        raise ValueError("There is no nucleotide sequence to translate")
    if what == "cds":
        records, codes = _translate_cds(chosen, code)
    else:
        records, codes = [], set()
        for item, record in chosen:
            table = code or genetic_code(record)
            codes.add(table)
            protein = _translated(record.seq, frame, table).removesuffix("*")
            if protein:
                records.append(_new_record(Seq(protein), item["name"], record, record.description, protein=True))
        if not records:
            raise ValueError("The sequences are shorter than a codon")
    base = items[0]["name"] if len(items) == 1 else "Sequences"
    name = f"{base} protein" + ("s" if len(records) > 1 else "")
    stops = sum("*" in str(r.seq) for r in records)
    return {"id": _add(records, name), "name": name, "count": len(records), "codes": sorted(codes), "stops": stops}


def _translate_alignment(item, frame, code):
    """Every three columns become one, so the rows stay aligned."""
    if frame not in (1, 2, 3):
        raise ValueError("An alignment is translated from column 1, 2 or 3")
    rows = read_records(Path(item["path"]), "fasta")
    if library.looks_protein("".join(str(r.seq) for r in rows[:5])):
        raise ValueError(f"{item['label']} is already protein")
    every, codes, texts = library.item_map(), set(), []
    for row in rows:
        source = every.get(library.row_source(item, row.id)[0])
        own = genetic_code(library.records(source)[0]) if not code and source and source["kind"] == "sequence" and not source["missing"] else 1
        codes.add(code or own)
        texts.append(_translated(row.seq, frame, code or own))
    width = len(texts[0])
    if width and all(t[-1] in "*-" for t in texts):  # the stop codons' column
        width -= 1
    if not width:
        raise ValueError("The alignment is shorter than a codon")
    texts = [t[:width] for t in texts]
    stops = sum("*" in t for t in texts)
    name = f"{item['name']} protein"
    records = [SeqRecord(Seq(t), id=r.id, name=r.id, description="") for r, t in zip(rows, texts)]
    new_id = library.same_folder(library.add_alignment(records, name), item)
    return {"id": new_id, "name": name, "count": len(rows), "codes": sorted(codes), "stops": stops}
