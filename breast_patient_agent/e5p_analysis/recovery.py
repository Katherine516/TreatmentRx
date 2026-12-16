"""Replay one stalled MIP with verified fallback. Only the recorded matrix is affected."""

from argparse import ArgumentParser
from pathlib import Path
from unittest.mock import patch
import hashlib
import numpy as np
from scipy.optimize import milp
from e5k.run import read
from e5p.run import worker, inputs
from selection_timing.snapshots import digest, atomic, sha
from .audit import require


def fingerprint(c, kwargs):
    con = kwargs["constraints"]
    if isinstance(con, (tuple, list)):
        con = con[0]
    return hashlib.sha256(
        b"".join(
            np.asarray(a).tobytes()
            for a in (
                c,
                con.A.toarray(),
                con.lb,
                con.ub,
                kwargs["bounds"].lb,
                kwargs["bounds"].ub,
                kwargs["integrality"],
            )
        )
    ).hexdigest()


MATRIX = "3cdc0b66baf4fd9df922b5cd3e0dc6599b2acbe5fe1c5ab13355dff59062ab59"
TARGET = "e5o.wide"


def recovered(archives, raw, work, mode):
    identity = digest(inputs(archives))
    require(read(raw / "launch.json")["identity"] == identity, "Replay lock")
    folder = work / "blocks"
    folder.mkdir(parents=True, exist_ok=False)
    stem = "e5j-02-rolling"
    for family in ("baseline", "earlier"):
        p = raw / "blocks" / (stem + "-" + family + ".json")
        if p.exists():
            z = read(p)
            require(
                z["identity"] == identity and z["checksum"] == digest(z["items"]),
                "Raw checkpoint",
            )
            if family == "earlier":
                z["items"] = z["items"][:1]
                z["checksum"] = digest(z["items"])
            atomic(folder / p.name, z)
    attempts = []

    def retry(c, **kw):
        if fingerprint(c, kw) != MATRIX:
            return milp(c, **kw)
        if mode == "retry":
            answer = milp(c, **{**kw, "options": dict(kw["options"], presolve=False)})
        else:
            # A stalled search yields no verified proposal for this window.
            from scipy.optimize import OptimizeResult

            answer = OptimizeResult(x=None, status=1, mip_node_count=0)
        attempts.append(dict(mode=mode, status=int(answer.status)))
        print("Handled stalled solve", attempts, flush=True)
        return answer

    with patch(TARGET + ".milp", retry):
        name, h = worker(archives, work, identity, "e5j", 2, "rolling", "earlier")
    # The same matrix occurs on the CW and DCW paths.
    require(len(attempts) == 2, "Unexpected retry count")
    atomic(
        work / "recovery.json",
        dict(
            mode=mode,
            identity=identity,
            matrix=MATRIX,
            target=TARGET,
            code=sha(Path(__file__)),
            attempts=attempts,
            record=name,
            sha=h,
        ),
    )


if __name__ == "__main__":
    p = ArgumentParser()
    for k in ("archives", "raw", "work"):
        p.add_argument(k, type=Path)
    p.add_argument("mode", choices=["retry", "fallback"])
    recovered(**vars(p.parse_args()))
