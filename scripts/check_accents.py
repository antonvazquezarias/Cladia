"""Real check that accents and other alphabets don't break anything: every basic tool with a
library, files, sequence names and a BLAST database named with them, as on a PC whose user is
"Antón". Run it without PYTHONUTF8 or PYTHONIOENCODING, which would hide problems."""
import json
import os
import random
import sys
import tempfile
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
sys.stdout.reconfigure(errors="replace")
ODD = "Antón Ñandú Łódź Á 海藻"  # (Á, Ł and the last two hold bytes Windows' encoding can't read)
_scratch = tempfile.TemporaryDirectory(prefix="cladia-accents-", ignore_cleanup_errors=True)
scratch = Path(_scratch.name) / ODD
os.environ["CLADIA_DATA"] = str(scratch / "data")
(scratch / "data/library").mkdir(parents=True)
(scratch / "data/.cladia").mkdir(parents=True)
from Bio import SeqIO
from cladia import bam_import, blastdb, config, execution, library, linux, mapping, projects
from cladia.tool_plugins import fasttree, iqtree, local_blast, mafft, mauve, minimap2, primer3, reference_annotation
from make_long_reads import simulate

failed = []


def check(name, action):
    try:
        action()
        print("ok     ", name, flush=True)
    except Exception as exc:
        failed.append(name)
        print("FAILED ", name, "-", str(exc)[-600:] or repr(exc), flush=True)
        if "-v" in sys.argv:
            traceback.print_exc()


def job(name):
    folder = scratch / f"{name} ñ"
    folder.mkdir()
    return {"id": "qa-" + name, "log": "", "outputs": [], "cores": 2, "progress": {}}, folder


def made(j):
    assert j["outputs"], j["log"][-500:]
    return library.get_item(j["outputs"][0]["id"])


execution.ensure_tools_image({"log": ""})
rng = random.Random(7)
base = "".join(rng.choices("ACGT", k=1500))
files = []
for i in range(5):
    seq = list(base)
    for p in rng.sample(range(1500), 120):
        seq[p] = rng.choice("ACGT")
    files.append(scratch / f"alga nº{i} é.fa")
    files[-1].write_text(f">Únic{i}_ñ Codium vermilára Á\n{''.join(seq)}\n", encoding="utf-8")
genome = SeqIO.read(ROOT / "tests/data/synthetic_mt.gb", "genbank")
genome.id = genome.name = "Ácido_Ł"
genome.description = "Codium vermilára, ría de Arousa 海藻"
for feature in genome.features:
    feature.qualifiers["note"] = ["anotación Á 海"]
truth = str(genome.seq).upper()
files.append(scratch / "xenoma mitocóndria.gb")
with open(files[-1], "w", encoding="utf-8") as out:
    SeqIO.write(genome, out, "genbank")
ids, errors = library.import_paths(files)
assert not errors, errors
*genes, reference = [library.get_item(i) for i in ids]


def align():
    j, work = job("mafft")
    mafft.run_alignment(j, work, genes, "aliñamento Á", "auto", True)
    names = [str(row) for row in library.alignment_rows(made(j))]
    assert any("Únic0_ñ" in name for name in names), names[0][:200]
    align.item = made(j)


def tree(program, module):
    j, work = job(program)
    module.run_tree(j, work, align.item, program, f"árbore {program}")
    text = Path(made(j)["path"]).read_text(encoding="utf-8")
    assert text.count("Unic") == 5, text
    print("        names in the tree:", text[:60])


def compare():
    j, work = job("mauve")
    mauve.run_comparison(j, work, genes[:2], "comparación Ł")
    made(j)


def primers():
    j, work = job("primer3")
    primer3.run_design(j, work, genes[0])
    made(j)


def annotate():
    bare = scratch / "sen anotación.fa"
    bare.write_text(f">Bará_Á\n{truth}\n", encoding="utf-8")
    target = library.get_item(library.import_paths([bare])[0][0])
    j, work = job("reference")
    reference_annotation.run_annotation(j, work, [target], reference, 0.3)
    assert library.records(made(j))[0].features


def blast():
    j, work = job("makedb")
    fasta = scratch / "base de datos ñ Á.fa"
    fasta.write_text("".join(f.read_text(encoding="utf-8") for f in files[:5]), encoding="utf-8")
    blastdb.build_job(j, work, str(fasta), "algas Galicia ñ Á")
    j, work = job("blast")
    local_blast.run_search(j, work, {"name": "Á", "label": "Á", "sequence": base, "id": genes[0]["id"]}, "blastn", blastdb.databases()[0])
    assert "Únic" in json.dumps(j, ensure_ascii=False, default=str) or j["outputs"], j["log"][-500:]


def map_reads():
    reads = scratch / "lecturas ñ Á.fq"
    simulate(truth, reads, error=.005, fasta=False)
    j, work = job("minimap2")
    minimap2.run_mapping(j, work, reference=reference, groups=mapping.read_groups([reads], "hifi"), output="mapeo Á",
                         read_type="hifi", save_bam=True)
    assert mapping and library.mapping_data(made(j))["summary"]["covered_percent"] > 99


def bam(name):
    sam = scratch / f"mapeo externo {name}.sam"
    rows = [f"r{n}\t0\t{name}\t{p + 1}\t60\t100M\t*\t0\t0\t{truth[p:p + 100]}\t{'I' * 100}"
            for n, p in enumerate(range(0, len(truth) - 100, 20))]
    sam.write_text(f"@HD\tVN:1.6\tSO:coordinate\n@SQ\tSN:{name}\tLN:{len(truth)}\n" + "\n".join(rows) + "\n", encoding="utf-8")
    refs, sorted_ = bam_import.references(sam, "sam")
    pairs, unmatched = bam_import.match(refs)
    if not pairs:  # (a sequence of that name)
        extra = scratch / f"{name}.fa"
        extra.write_text(f">{name}\n{truth}\n", encoding="utf-8")
        library.import_paths([extra])
        pairs, unmatched = bam_import.match(refs)
    j, work = job(f"bam{len(failed)}{ord(name[-1])}")
    bam_import.bam_job(j, work, str(sam), "sam", sorted_, [(it["id"], ref) for it, ref in pairs], unmatched)
    assert library.mapping_data(made(j))["summary"]["covered_percent"] > 95


def project():
    target = scratch / "proxecto ñ Á.zip"
    projects.export_zip(target, include_history=True)
    staging = scratch / "revisión"
    staging.mkdir()
    projects.validate_zip(target, staging)


def round_trip():
    record = library.records(library.get_item(reference["id"]))[0]
    kept = (record.name, record.description, [f.qualifiers["note"] for f in record.features if "note" in f.qualifiers][:1])
    assert "海藻" in record.description and "anotación Á 海" in str(kept), kept


def new_linux():
    linux.LINUX_DIR = scratch / "AppData ñ" / "linux"
    linux.LINUX_DIR.mkdir(parents=True)
    linux.DISTRO = "Cladia-accents"  # (not there: a trial one is made and removed)
    tempfile.tempdir = str(linux.LINUX_DIR)
    linux.check_start()


check("names and notes kept", round_trip)
check("MAFFT", align)
check("IQ-TREE", lambda: tree("iqtree", iqtree))
check("FastTree", lambda: tree("fasttree", fasttree))
check("Mauve", compare)
check("Primer3", primers)
check("annotation from a reference", annotate)
check("local BLAST", blast)
check("mapping reads", map_reads)
for name in ("mito_ñ", "mito_Á", "mito_Ł"):
    check(f"BAM import, reference {name}", lambda: bam(name))
check("project ZIP", project)
if os.name == "nt":
    check("a new Linux in such a folder", new_linux)
sys.exit(f"{len(failed)} failed: {', '.join(failed)}" if failed else 0)
