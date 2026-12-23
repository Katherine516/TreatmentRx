"""E5p replay with the documented one-matrix numerical repair."""

from argparse import ArgumentParser
from pathlib import Path
from unittest.mock import patch

from scipy.optimize import milp
from e5p import run
from e5p.run import worker as original
from .recovery import fingerprint, MATRIX, TARGET


def repaired(c, **kwargs):
    if fingerprint(c, kwargs) == MATRIX:
        kwargs["options"] = dict(kwargs["options"], presolve=False)
    return milp(c, **kwargs)


def safe_worker(archives, out, identity, s, i, v, family):
    args = archives, out, identity, s, i, v, family
    if (s, i, v, family) == ("e5j", 2, "rolling", "earlier"):
        with patch(TARGET + ".milp", repaired):
            return original(*args)
    return original(*args)


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("archives", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--jobs", type=int, default=14)
    p.add_argument("--resume", action="store_true")
    with patch.object(run, "worker", safe_worker):
        run.run(**vars(p.parse_args()))
