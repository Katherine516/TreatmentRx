"""Package only the LaTeX project. Validate it after extraction to a clean directory."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED
import shutil
import subprocess
import re

HERE = Path(__file__).resolve().parent
FILES = """main.tex authors.tex methods.tex tracing.tex results.tex discussion.tex extensions.tex
supporting.tex ensemble.tex references.bib wiley-article.cls vancouver-authoryear.bst
figures/e1_tradeoff.png figures/loop.tex figures/benchmark.tex figures/loop.pdf
figures/benchmark.pdf data/loop.dat data/benchmark.dat figures/account.tex
data/known_main.tex data/known_other.tex data/known_twins.tex
data/eleven_account.tex data/eleven_silence.tex""".split()


def refresh():
    """Cache the two expensive plots. Source for live editing travels with the ZIP."""
    with TemporaryDirectory() as work:
        for name in ("loop", "benchmark"):
            preamble = r"""\documentclass[border=2pt]{standalone}
\usepackage[T1]{fontenc}
\usepackage[default]{lato}
\usepackage{amsmath,pgfplots}
\pgfplotsset{compat=1.17}
"""
            main = (HERE / "main.tex").read_text()
            colors = "\n".join(
                s for s in main.splitlines() if s.startswith(r"\definecolor")
            )
            path = Path(work) / f"{name}.tex"
            path.write_text(
                preamble
                + colors
                + "\n"
                + r"\begin{document}\input{figures/"
                + name
                + r"}\end{document}"
            )
            subprocess.run(
                [
                    "pdflatex",
                    "-halt-on-error",
                    "-interaction=nonstopmode",
                    f"-output-directory={work}",
                    str(path),
                ],
                cwd=HERE,
                check=True,
            )
            shutil.copyfile(path.with_suffix(".pdf"), HERE / "figures" / f"{name}.pdf")


def package(live=False):
    with TemporaryDirectory() as work:
        dest = Path(work) / "TreatmentRx-Overleaf.zip"
        with ZipFile(dest, "w", compression=ZIP_DEFLATED) as z:
            for file in FILES:
                z.write(HERE / file, file)
        root = Path(work) / "clean"
        with ZipFile(dest) as z:
            if z.testzip() or set(z.namelist()) != set(FILES):
                raise ValueError("Invalid archive")
            z.extractall(root)
        if live:
            main = root / "main.tex"
            main.write_text(
                main.read_text().replace(r"\liveplotsfalse", r"\liveplotstrue")
            )
        subprocess.run(
            [
                "latexmk",
                "-pdf",
                "-interaction=nonstopmode",
                "-halt-on-error",
                "main.tex",
            ],
            cwd=root,
            check=True,
        )
        log = (root / "main.log").read_text(errors="replace")
        if re.search(
            r"(?:Citation|Reference) .+ undefined|undefined (?:references|citations)|multiply defined|Overfull \\[hv]box|Missing character:|^!",
            log,
            re.M,
        ):
            raise ValueError(
                [
                    line
                    for line in log.splitlines()
                    if "Warning:" in line
                    or "Overfull" in line
                    or "Missing character" in line
                ]
            )
        if (
            "Warning--" in (root / "main.blg").read_text()
            or not (root / "main.bbl").stat().st_size
        ):
            raise ValueError("Check references")
        if not live:
            shutil.copyfile(root / "main.pdf", HERE / "main.pdf")
            shutil.copyfile(dest, HERE / dest.name)
        print("Clean build verified", "live" if live else "cached", len(FILES), "files")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--check-live", action="store_true")
    args = parser.parse_args()
    if args.refresh:
        refresh()
    package()
    if args.check_live:
        package(True)
