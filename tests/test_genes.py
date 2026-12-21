"""Extracting a gene from many genomes, translating to protein, restriction sites."""

import pytest
from Bio.Seq import Seq
from Bio.SeqFeature import CompoundLocation, SeqFeature, SimpleLocation
from Bio.SeqRecord import SeqRecord
from fastapi.testclient import TestClient

from cladia import config, enzymes, library
from cladia.server import app

CDS = "ATGTGATTTGCATAA"  # M W F A * with code 4 (TGA = W)
REVERSED = str(Seq(CDS).reverse_complement())


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "APP_DIR", tmp_path / ".cladia")
    library.ensure_folders()
    return TestClient(app)


def feature(start, end, strand=1, kind="CDS", **q):
    return SeqFeature(SimpleLocation(start, end, strand=strand), type=kind, qualifiers={k: [v] for k, v in q.items()})


def genome(name, seq, features, organism="Fucus vesiculosus"):
    record = SeqRecord(Seq(seq), id=name, name=name, features=[
        feature(0, len(seq), kind="source", organism=organism, organelle="mitochondrion"), *features])
    record.annotations.update(molecule_type="DNA", topology="circular", organism=organism)
    return record


def two_genomes():
    a = genome("Gen_A", "CCCCC" + CDS + "GGGGG", [feature(5, 20, gene="cox1", label="my label"), feature(20, 25, kind="tRNA", gene="trnM")])
    b = genome("Gen_B", "TT" + REVERSED + "TT" + CDS, [feature(2, 17, -1, gene="COX1"), feature(19, 34, gene="cox1")], "Fucus serratus")
    return library.add_list([a, b], "genomes")


def test_gene_from_every_genome_whatever_strand_and_case(client):
    source = two_genomes()
    seen = client.post("/api/genes", json={"ids": [source]}).json()
    assert seen["sequences"] == 2
    cox1 = next(g for g in seen["genes"] if g["type"] == "CDS")
    assert (cox1["name"], cox1["sequences"], cox1["copies"]) == ("cox1", 2, 3)

    made = client.post("/api/genes/extract", json={"ids": [source], "genes": [
        {"type": "CDS", "name": "cox1"}, {"type": "tRNA", "name": "trnM"}]}).json()["lists"]
    assert [(m["name"], m["count"], m["missing"]) for m in made] == [("cox1", 2, []), ("Gen_A trnM", 1, ["Gen_B"])]
    records = [library.records(c)[0] for c in library.children(library.get_item(made[0]["id"]))]
    assert [r.name for r in records] == ["Gen_A", "Gen_B"]  # the identical second copy only once
    assert {str(r.seq) for r in records} == {CDS}
    assert records[1].annotations["organism"] == "Fucus serratus"
    assert records[0].features[-1].qualifiers["transl_table"] == ["4"]


def test_joined_gene_and_different_copies(client):
    joined = SeqFeature(CompoundLocation([SimpleLocation(0, 6, strand=1), SimpleLocation(10, 19, strand=1)]),
                        type="CDS", qualifiers={"gene": ["cox1"]})
    source = library.add_sequence(genome("G", CDS[:6] + "CCCC" + CDS[6:] + "ATGTAA", [joined, feature(19, 25, gene="cox1")]), "G")
    made = client.post("/api/genes/extract", json={"ids": [source], "genes": [{"type": "CDS", "name": "cox1"}]}).json()["lists"]
    records = [library.records(c)[0] for c in library.children(library.get_item(made[0]["id"]))]
    assert [(r.name, str(r.seq)) for r in records] == [("G", CDS), ("G_2", "ATGTAA")]


def test_extract_as_protein_uses_the_genomes_code(client):
    source = two_genomes()
    made = client.post("/api/genes/extract", json={"ids": [source], "protein": True, "genes": [{"type": "CDS", "name": "cox1"}]}).json()["lists"][0]
    children = library.children(library.get_item(made["id"]))
    assert [str(library.records(c)[0].seq) for c in children] == ["MWFA", "MWFA"]
    assert all(c["protein"] for c in children)
    bad = client.post("/api/genes/extract", json={"ids": [source], "protein": True, "genes": [{"type": "tRNA", "name": "trnM"}]})
    assert bad.status_code == 400


def test_translate_cds_and_whole(client):
    source = two_genomes()
    made = client.post("/api/translate", json={"ids": [source]}).json()
    assert (made["count"], made["codes"], made["stops"]) == (3, [4], 0)
    gene = library.add_sequence(SeqRecord(Seq("C" + CDS), id="x", name="x", annotations={"molecule_type": "DNA"}), "x")
    whole = client.post("/api/translate", json={"ids": [gene], "what": "whole", "frame": 2}).json()
    assert whole["codes"] == [1] and whole["stops"] == 1  # TGA is a stop with the standard code
    assert str(library.records(library.get_item(whole["id"]))[0].seq) == "M*FA"
    picked = client.post("/api/translate", json={"ids": [gene], "what": "whole", "frame": 2, "code": 4}).json()
    assert str(library.records(library.get_item(picked["id"]))[0].seq) == "MWFA"
    assert client.post("/api/translate", json={"ids": [gene]}).status_code == 400  # it has no CDS


def test_translate_alignment_keeps_rows_aligned(client):
    rows = [SeqRecord(Seq(s), id=n) for n, s in (("a", "ATG---TTTTAA"), ("b", "ATGGC-TTTTAA"))]
    item = library.add_alignment(rows, "aln")
    made = client.post("/api/translate", json={"ids": [item]}).json()
    protein = library.get_item(made["id"])
    assert protein["kind"] == "alignment"
    assert [str(r.seq) for r in library.records(protein)] == ["M-F", "MXF"]
    assert client.post("/api/translate", json={"ids": [made["id"]]}).status_code == 400


def test_restriction_sites(client):
    found = {e["name"]: e for e in client.post("/api/restriction", json={"sequence": "AAAGAATTCAAA"}).json()}
    assert found["EcoRI"] == {"name": "EcoRI", "site": "G^AATTC", "ends": "5′", "count": 1, "cuts": [4]}  # G | AATTC
    assert found["BamHI"]["count"] == 0
    # a site across the origin only counts in a circle
    across = "TTCAAAAAAGAA"
    count = lambda circular: next(e for e in enzymes.cuts(across, circular) if e["name"] == "EcoRI")
    assert count(False)["count"] == 0
    assert count(True)["cuts"] == [10]
    assert enzymes.cuts("") == []
    assert not {"MspJI", "LpnPI"} & {e["name"] for e in enzymes.cuts("ACGT", every=True)}


def test_alignment_figure(client):
    item = library.add_alignment([SeqRecord(Seq("ACGT"), id="a"), SeqRecord(Seq("AC-T"), id="b")], "aln")
    made = client.post("/api/figures", json={"source": item}).json()
    assert client.get(f"/api/figure/{made['id']}").json()["of"] == "alignment"


def test_extract_is_one_undo_step_in_its_sources_folder(client):
    client.headers["X-Cladia-Window"] = "genes"
    source = two_genomes()
    library.add_folder("Mito")
    library.move([source], "Mito")
    made = client.post("/api/genes/extract", json={"ids": [source], "genes": [
        {"type": "CDS", "name": "cox1"}, {"type": "tRNA", "name": "trnM"}]}).json()["lists"]
    assert {library.get_item(m["id"])["folder"] for m in made} == {"Mito"}
    assert client.post("/api/library/action-history", json={"redo": False}).status_code == 200
    assert not {m["id"] for m in made} & {i["id"] for i in library.items()}
