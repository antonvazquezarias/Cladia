"""Extracting genes, translating to protein and restriction sites."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from . import enzymes, genes, library
from .request_context import IdsRequest, ResultDestination, _item, _record_created, _result_folder

router = APIRouter()


def _chosen(ids, kinds):
    items = [_item(i) for i in ids]
    if not items or any(it["kind"] not in kinds for it in items):
        raise HTTPException(400, "Choose sequences or sequence lists")
    return items


class GenePick(BaseModel):
    type: str
    name: str


class GenesRequest(ResultDestination):
    ids: list[str]
    genes: list[GenePick]
    protein: bool = False


class TranslateRequest(ResultDestination):
    ids: list[str]
    what: str = "cds"         # "cds" or "whole" (an alignment is always whole)
    frame: int = 1            # 1-3, or -1 to -3 on the other strand
    code: int | None = None   # None: each sequence's own


class CutsRequest(BaseModel):
    sequence: str
    circular: bool = False
    every: bool = False


@router.post("/api/genes")
def list_genes(req: IdsRequest):
    """The genes annotated in the sequences and how many of them have each."""
    return genes.survey(_chosen(req.ids, ("sequence", "list")))


def _publish(req, items, make):
    """Runs `make` and puts what it added ([{id, ...}]) in the folder, as one undo step."""
    folder = _result_folder(req, items)  # (refuses an ambiguous one before anything is made)
    try:
        with library._writing:
            made = make()
            ids = [m["id"] for m in made]
            library.move(ids, folder)
            _record_created(ids)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return made


@router.post("/api/genes/extract")
def extract_genes(req: GenesRequest):
    items = _chosen(req.ids, ("sequence", "list"))
    if not req.genes:
        raise HTTPException(400, "Tick at least one gene")
    return {"lists": _publish(req, items, lambda: genes.extract(items, [g.model_dump() for g in req.genes], req.protein))}


@router.post("/api/translate")
def translate(req: TranslateRequest):
    items = _chosen(req.ids, ("sequence", "list", "alignment"))
    if len(items) > 1 and any(it["kind"] == "alignment" for it in items):
        raise HTTPException(400, "Translate one alignment at a time")
    if req.frame not in (1, 2, 3, -1, -2, -3):
        raise HTTPException(400, "The reading frame is 1 to 3, or -1 to -3")
    return _publish(req, items, lambda: [genes.translate(items, req.what, req.frame, req.code)])[0]


@router.post("/api/restriction")
def restriction(req: CutsRequest):
    """Restriction sites of a sequence as shown, saved or not."""
    return enzymes.cuts(req.sequence, req.circular, req.every)
