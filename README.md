# Cladia

A desktop workbench for sequences, alignments, genome maps and phylogenetic trees.
Keep a local sequence library, run analysis tools, inspect results and prepare
figures in one application. Cladia runs on Windows 10 and 11, and on Linux
(Ubuntu 24.04+, Debian 13+).

## What you can do

- **Organize sequences:** import GenBank, EMBL, FASTA, GFF3, SnapGene and Sanger
  traces; manage folders, annotations and metadata in a local library.
- **Inspect and edit:** linear and circular sequence views, alignment gap editing,
  GC-content and GC-skew tracks, read mappings and assembly graphs.
- **Run analyses:** alignment with MAFFT, de novo annotation with MFannot, annotation
  from a reference, trees with IQ-TREE or FastTree, read mapping with minimap2,
  local or NCBI BLAST, primer design and in-silico PCR.
- **Prepare figures:** edit tree, alignment, genome-map and genome-comparison figures;
  export SVG, PDF, PNG or TIFF.
- **Share work:** export a whole project as one ZIP file for a colleague.

## Installing

Download **Cladia-setup-&lt;date&gt;.exe** from the
[latest release](https://github.com/antonvazquezarias/Cladia/releases/latest) and run it.
It installs for your user only, without administrator rights, and adds Cladia to
the Start menu. Choose **Custom** to add optional tools at the same time.
Uninstalling keeps your library.

The analysis tools run in Linux through WSL 2, which the installer sets up if your
PC doesn't have it yet. That is the one step Windows asks permission for, and it may
need a restart. Setup downloads the basic tools too, which takes a few minutes; larger
ones you didn't tick are downloaded the first time you use them.

The installer isn't code-signed yet, so Windows SmartScreen may warn about it:
choose *More info › Run anyway*. See the
**[installation guide](docs/INSTALLATION.md)** for details and troubleshooting.

**On Linux**, download **Cladia-linux-setup-&lt;date&gt;.sh** from the same release and
run `sh Cladia-linux-setup-<date>.sh` in a terminal. It installs Cladia for your
user and adds it to the applications menu. It installs the system packages it
needs with `apt`, which asks for your password. The analysis tools run in a Podman
container that Cladia manages. See the
**[Linux installation guide](docs/INSTALLATION_LINUX.md)**.

## Using it

The **[user guide](docs/USER_GUIDE.md)** (also under **?** in the app) covers
importing, editing, viewers, analysis tools, figures, jobs and sharing projects.

Imported files are copied into your library (`%USERPROFILE%\Cladia`); Cladia
works on those copies and never changes the originals. Edits keep saved versions
you can go back to, but these live beside the library: they are not a backup.

## More tools

**Settings › Tools** lists every tool. Optional ones are downloaded when you install
them there: Clustal Omega, MUSCLE, MACSE, trimAl, ClipKIT, RAxML-NG, MrBayes,
tRNAscan-SE, ARAGORN, GetOrganelle and the Krait repeat finder. Once installed,
they appear in the tool dialogs.

## Development

To run Cladia from the source code, or to contribute, see
[CONTRIBUTING.md](CONTRIBUTING.md) and the [documentation index](docs/README.md).

## License

Cladia is released under the [MIT License](LICENSE). The analysis programs it
runs are downloaded onto your PC under their own licenses; none is included in
this repository (see [the license audit](docs/LICENSE_AUDIT.md)). Please cite the
tools you use: every job's log lists their citations.
