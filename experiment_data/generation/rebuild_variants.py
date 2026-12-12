"""Regenerate the 60 alignment and 27 traffic inputs from the original EM files."""
import argparse
import csv
import gzip
import hashlib
import math
import struct
from pathlib import Path
from statistics import NormalDist

import numpy as np

INPUTS = Path(__file__).resolve().parents[1] / "instances"


def build(entry, folder):
    raw = raw_load(INPUTS / "inputs" / (entry["case_id"] + ".bin.gz"))
    out = folder / (entry["variant_id"] + ".bin.gz")
    if entry["family"] == "alignment":
        costs = np.array([a[2] for a in raw["arcs"]])
        rank = np.argsort(np.argsort(costs, kind="stable"), kind="stable")
        nd = NormalDist()
        z = np.array([nd.inv_cdf((r + 0.5) / len(costs)) for r in rank])
        noise = np.random.default_rng(int(entry["seed"])).standard_normal(len(costs))
        rho = float(entry["rho"])
        scores = rho * z + math.sqrt(1 - rho**2) * noise
        aligned = np.empty_like(costs)
        aligned[np.argsort(scores, kind="stable")] = np.sort(costs)
        ratio = raw["Q"] / raw["R"]
        if entry["mode"] == "propmid":
            ratio = ratio.mean(axis=1, keepdims=True)
        raw["R"] = (raw["R"].mean(axis=1, keepdims=True) / costs.mean()) * aligned[None, :]
        raw["Q"] = raw["R"] * ratio
    elif entry["family"] == "traffic":
        k = float(entry["K_I"])
        raw["arcs"] = [(a, b, c, t, k * impact, cost) for a, b, c, t, impact, cost in raw["arcs"]]
    else:
        raise ValueError(entry["family"])
    write(out, raw)
    # Compression headers can differ by Python and operating system.
    digest = hashlib.sha256(gzip.decompress(out.read_bytes())).hexdigest()
    if digest != entry["uncompressed_sha256"]:
        ref = raw_load(INPUTS / entry["input_file"])
        if any(ref[k] != raw[k] for k in ("n", "fac", "tasks", "budget", "gu", "gv", "nominal", "ts")):
            raise ValueError(out.name + " base field mismatch")
        for key in ("arcs", "R", "Q"):
            np.testing.assert_allclose(raw[key], ref[key], atol=1e-11, rtol=1e-13, err_msg=out.name)
        return False
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with (INPUTS / "variants_manifest.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    if any((args.output / (r["variant_id"] + ".bin.gz")).exists() for r in rows):
        raise FileExistsError("Please use a fresh output folder.")
    same = sum(build(r, args.output) for r in rows)
    print(f"Verified {len(rows)} variants, {same} with identical uncompressed bytes.")


def raw_load(path):
    """Read every field, preserving order, for byte-exact round trips."""
    with gzip.open(path, "rb") as f:

        def u(fmt):
            st = struct.Struct(">" + fmt)
            return st.unpack(f.read(st.size))

        (ln,) = u("H")
        hdr = f.read(ln)
        if hdr != b"HAZMAT_EFFECTIVE_INPUT_V1":
            raise ValueError("Unknown input format")
        n, S, M, A = u("4i")
        budget, gu, gv, nominal = u("3d?")
        fac = [u("id") for _ in range(M)]
        tasks = [u("i3d") for _ in range(S)]
        (ts,) = u("?")
        arcs = []
        R = np.zeros((S, A))
        Q = np.zeros((S, A))
        for a in range(A):
            arcs.append(u("2i4d"))
            if ts:
                for s in range(S):
                    R[s, a], Q[s, a] = u("2d")
            else:
                r, q = u("2d")
                R[:, a] = r
                Q[:, a] = q
        assert not f.read(1)
    return dict(
        n=n, budget=budget, gu=gu, gv=gv, nominal=nominal, fac=fac, tasks=tasks, ts=ts, arcs=arcs, R=R, Q=Q
    )


def write(path, raw, R=None, Q=None, gv=None):
    R = raw["R"] if R is None else R
    Q = raw["Q"] if Q is None else Q
    gv = raw["gv"] if gv is None else gv
    S, A, M = len(raw["tasks"]), len(raw["arcs"]), len(raw["fac"])
    out = bytearray()
    p = lambda fmt, *v: out.extend(struct.pack(">" + fmt, *v))
    hdr = b"HAZMAT_EFFECTIVE_INPUT_V1"
    p("H", len(hdr))
    out.extend(hdr)
    p("4i", raw["n"], S, M, A)
    p("3d?", raw["budget"], raw["gu"], float(gv), raw["nominal"])
    for f in raw["fac"]:
        p("id", *f)
    for t in raw["tasks"]:
        p("i3d", *t)
    p("?", True)
    for a, arc in enumerate(raw["arcs"]):
        p("2i4d", *arc)
        for s in range(S):
            p("2d", float(R[s, a]), float(Q[s, a]))
    with open(path, "wb") as fh, gzip.GzipFile(fileobj=fh, mode="wb", mtime=0) as f:
        f.write(bytes(out))


if __name__ == "__main__":
    main()
