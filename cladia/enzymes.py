"""Where restriction enzymes cut a sequence (Biopython's copy of REBASE)."""

from functools import lru_cache

from Bio.Seq import Seq

# The enzymes most labs have in the freezer; "all" is every one sold
COMMON = """AccI AclI AfeI AflII AgeI ApaI ApaLI AscI AseI AvaI AvrII BamHI BclI BglI BglII BsaI BsmBI BspHI
BsrGI BssHII BstBI BstEII BstXI ClaI DdeI DpnI DraI EagI EcoRI EcoRV FseI HaeII HaeIII HhaI HincII HindIII HinfI
HpaI HpaII KpnI MboI MfeI MluI MscI MseI MspI NaeI NarI NcoI NdeI NheI NotI NruI NsiI PacI PciI PmeI PmlI PstI
PvuI PvuII RsaI SacI SacII SalI SbfI ScaI SfiI SmaI SnaBI SpeI SphI SspI StuI StyI SwaI TaqI XbaI XhoI XmaI""".split()
METHYLATED = {"MspJI", "LpnPI", "FspEI", "SgeI", "AspBHI"}  # cut only methylated DNA: a sequence can't tell where
MOST = 2000  # cuts sent per enzyme: beyond that only their number is of use


@lru_cache(maxsize=2)
def _enzymes(every):
    from Bio.Restriction import AllEnzymes, CommOnly  # (slow to import: only when asked for)
    if every:
        chosen = CommOnly
    else:
        by_name = {str(e): e for e in AllEnzymes}
        chosen = [by_name[n] for n in COMMON]
    return sorted((e for e in chosen if not e.is_unknown() and str(e) not in METHYLATED), key=lambda e: str(e).casefold())


def cuts(sequence, circular=False, every=False):
    """[{name, site, ends, count, cuts}]: cuts are the 1-based positions of the base
    just before each cut on the strand shown, whichever way the site lies."""
    from Bio.Restriction.Restriction import FormattedSeq
    text = "".join(sequence.upper().replace("U", "T").replace("-", "").split())
    if not text:
        return []
    prepared = FormattedSeq(Seq(text), linear=not circular)
    n, result = len(text), []
    for enzyme in _enzymes(every):
        # Biopython gives the first base after the cut
        places = sorted({(p - 2) % n + 1 for p in enzyme.search(prepared)})
        ends = "blunt" if enzyme.is_blunt() else "5′" if enzyme.is_5overhang() else "3′"
        result.append({"name": str(enzyme), "site": enzyme.elucidate().replace("_", ""), "ends": ends,
                       "count": len(places), "cuts": places if len(places) <= MOST else []})
    return result
