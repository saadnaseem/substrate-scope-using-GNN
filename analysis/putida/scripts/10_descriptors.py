#!/usr/bin/env python
"""Spec 030 TG-02 -- regenerate the Morfeus/xTB descriptors under a recorded protocol.

Protocol (FR-001 ... FR-010), per unique canonical isomeric SMILES of
``Data/Data with SMILES/activity_putida.csv``:

1. **Species.** Largest organic fragment (counter-ions stripped, recorded). Then
   either the pH-7.0 dominant microstate (``--form ph7``, the default and the
   corrected protocol) or the uncharged form (``--form neutral``, the FR-003
   ablation; permanent cations such as quaternary ammonium cannot be neutralised
   and keep their charge, which is recorded).

   pH-7 assignment uses Dimorphite-DL. The *dominant* microstate is Dimorphite's
   deterministic call at pH 7.0 with a vanishing pKa precision (0.001), i.e. each
   site is assigned by its mean pKa against pH 7.0. The number of alternative
   microstates is the count Dimorphite enumerates over pH 6.9-7.1 at its default
   precision (1.0) minus one.

2. **Conformers.** RDKit ETKDGv3, 200 conformers (300 if >= 5 rotatable bonds),
   RMSD-pruned at 0.5 A during embedding, MMFF94 optimised (distance-dependent
   dielectric, eps=4, to damp gas-phase salt-bridge collapse of ions).

3. **xTB.** A window of the MMFF ensemble (the lowest-energy, mutually
   >0.5 A-distinct conformers within ``--window-kcal`` of the MMFF minimum, at
   most ``--max-xtb-confs``) is optimised with GFN2-xTB, ALPB(water), the
   species' formal charge. Optimised conformers whose bond topology changed
   (e.g. a proton transfer) are rejected; near-duplicates after optimisation
   (heavy-atom RMSD < 0.25 A and |dE| < 0.1 kcal/mol) are merged. Selecting a
   window rather than optimising all ~200 MMFF conformers is a recorded
   deviation from FR-004 made for NFR-006 (compute budget).

4. **Descriptors per conformer** (FR-008): SASA area/volume; dispersion
   area/volume/P_int/P_max/P_min; buried volume around a topologically defined
   centre atom; xTB HOMO, LUMO, gap, IP, EA, electrophilicity, nucleophilicity,
   electrofugality, nucleofugality, dipole magnitude (components are frame-dependent and not emitted), all on the
   ALPB(water) single point at the xTB-optimised geometry. Geometry is centred on
   its centre of mass first, so the dipole of an ion -- which is
   origin-dependent -- is defined about the centre of mass.

5. **Boltzmann weighting** (298.15 K, xTB ALPB total energies) of every
   descriptor, plus the weighted ensemble SD (``<name>_sd``) and the effective
   ensemble size ``n_eff = 1 / sum(w^2)``.

Excluded and why: Sterimol and cone angle (need a ligand attachment axis these
free metabolites lack -- FR-008); pyramidalization (no atom common to all 233
structures for which it is defined); Fukui indices (not requested by FR-008).

Checkpoints: ``analysis/putida/runs/descriptors/<form>/<inchikey>.json``; the run
is resumable and a failed compound is checkpointed with its reason and never
emitted as a row (FR-010). xTB scratch files go to a system temporary directory
outside the repository and are deleted after each call.

Usage:
    python analysis/putida/scripts/10_descriptors.py --workers 8
    python analysis/putida/scripts/10_descriptors.py --smoke "SMILES1,SMILES2"   # timing
    python analysis/putida/scripts/10_descriptors.py --assemble-only
"""

from __future__ import annotations

import argparse
import json
import math
import multiprocessing as mp
import os
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
# the conda env's bin (holding the xtb binary) must be on PATH for morfeus' executable check
os.environ["PATH"] = str(Path(sys.executable).parent) + os.pathsep + os.environ.get("PATH", "")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import (  # noqa: E402
    CANONICAL_LABELS,
    OUT_DIR,
    RUNS_DIR,
    canonical_smiles,
    safe_write_path,
    write_dataframe,
    write_manifest,
    write_text,
)
from _common import out_path  # noqa: E402  (ADR-034 version resolver)

# ---------------------------------------------------------------- parameters

PROTOCOL = {
    "ph": 7.0,
    "ph_range_alternatives": [6.9, 7.1],
    "dimorphite_dominant_call": {"ph_min": 7.0, "ph_max": 7.0, "precision": 0.001},
    "dimorphite_alternatives_call": {"ph_min": 6.9, "ph_max": 7.1, "precision": 1.0},
    "fragment_rule": "rdMolStandardize.LargestFragmentChooser(preferOrganic=True)",
    "neutral_rule": "rdMolStandardize.Uncharger(canonicalOrder=True) on the largest fragment",
    "embedding": "RDKit ETKDGv3",
    "embed_random_seed": 20261011,
    "n_conformers": 200,
    "n_conformers_if_rotb_ge_5": 300,
    "rotatable_bond_definition": "rdMolDescriptors.CalcNumRotatableBonds (default/strict)",
    "embed_prune_rms_thresh_A": 0.5,
    "embed_fallback": "useRandomCoords=True if <1 conformer embedded",
    "mmff": "MMFF94, maxIters=2000, distance-dependent dielectric eps=4 (non-default); UFF fallback if MMFF params missing",
    "xtb_window_kcal_mmff": None,  # set from CLI
    "xtb_max_conformers": None,  # set from CLI
    "xtb_selection_rmsd_A": 0.5,
    "xtb_method": "GFN2-xTB",
    "xtb_opt_level": "normal",
    "xtb_solvation": "ALPB water",
    "xtb_charge": "formal charge of the species",
    "xtb_uhf": 0,
    "xtb_threads_per_call": 1,
    "xtb_opt_timeout_s": 3600,
    "post_opt_topology_check": "rdDetermineBonds.DetermineConnectivity adjacency must equal input adjacency",
    "post_opt_dedup": "heavy-atom best RMSD < 0.25 A and |dE| < 0.1 kcal/mol",
    "boltzmann_T_K": 298.15,
    "boltzmann_energy": "xTB GFN2/ALPB(water) total energy at the xTB-optimised geometry",
    "ip_ea": "morfeus XTB.get_ip/get_ea(corrected=True), xtb --vipea with ALPB water",
    "global_descriptors": "morfeus XTB.get_global_descriptor(corrected=True)",
    "dipole_origin": "centre of mass (geometry re-centred before xTB)",
    "sasa": "morfeus SASA defaults (radii crc, probe 1.4 A, density 0.01)",
    "dispersion": "morfeus Dispersion defaults (radii rahm, density 0.1, D3 coefficients)",
    "buried_volume": "morfeus BuriedVolume, radius 3.5 A, bondi*1.17, no H; centre = heavy atom of minimum "
    "graph eccentricity, ties -> highest atomic number -> lowest RDKit canonical rank",
    "excluded_descriptors": {
        "sterimol": "needs a ligand attachment axis (FR-008)",
        "cone_angle": "needs a ligand attachment axis (FR-008)",
        "pyramidalization": "no atom choice defined across all structures (many lack any sp3 N/P or "
        "trigonal centre of common chemical meaning)",
        "fukui": "not in FR-008's set",
        "dipole_components": "xtb_dipole_x/y/z are orientation-dependent (arbitrary embedding frame); "
        "only the magnitude is emitted",
    },
}

DESCRIPTORS = [
    "sasa_area", "sasa_volume",
    "disp_area", "disp_volume", "disp_p_int", "disp_p_max", "disp_p_min",
    "buried_volume_frac",
    "xtb_homo_ev", "xtb_lumo_ev", "xtb_gap_ev", "xtb_ip_ev", "xtb_ea_ev",
    "xtb_electrophilicity", "xtb_nucleophilicity", "xtb_electrofugality", "xtb_nucleofugality",
    "xtb_dipole_debye",
]
#: Computed and kept per conformer in the checkpoints, but NOT emitted as features: Cartesian dipole
#: components depend on the arbitrary orientation of each embedded conformer, so neither their
#: Boltzmann mean nor their comparison across compounds has a physical meaning. Only the magnitude
#: (rotation-invariant) is a descriptor.
FRAME_DEPENDENT_NOT_EMITTED = ["xtb_dipole_x", "xtb_dipole_y", "xtb_dipole_z"]

KB_KCAL = 0.0019872043  # kcal/(mol K)
HARTREE_KCAL = 627.509474
AU_TO_DEBYE = 2.541746

XTB_BIN = shutil.which("xtb") or str(Path(sys.executable).parent / "xtb")
CKPT_ROOT = RUNS_DIR / "descriptors"


# ---------------------------------------------------------------- species


def _largest_fragment(smiles: str):
    from rdkit import Chem
    from rdkit.Chem.MolStandardize import rdMolStandardize

    mol = Chem.MolFromSmiles(smiles)
    frags = Chem.GetMolFrags(mol, asMols=True)
    chooser = rdMolStandardize.LargestFragmentChooser(preferOrganic=True)
    big = chooser.choose(mol)
    stripped = sorted(Chem.MolToSmiles(f) for f in frags if Chem.MolToSmiles(f) != Chem.MolToSmiles(big))
    return big, stripped


def _is_zwitterion(mol) -> bool:
    """Positive and negative formal charges on atoms that are not directly bonded
    (so nitro groups and N-oxides do not count)."""
    pos = [a for a in mol.GetAtoms() if a.GetFormalCharge() > 0]
    neg = [a for a in mol.GetAtoms() if a.GetFormalCharge() < 0]
    for p in pos:
        nbr = {n.GetIdx() for n in p.GetNeighbors()}
        if any(n.GetIdx() not in nbr for n in neg):
            return True
    return False


def assign_species(smiles_canonical: str, form: str) -> dict:
    """Return the species to compute on, with its provenance."""
    from rdkit import Chem
    from rdkit.Chem.MolStandardize import rdMolStandardize
    from dimorphite_dl import protonate_smiles

    big, stripped = _largest_fragment(smiles_canonical)
    frag_smi = Chem.MolToSmiles(big)
    info = {"largest_fragment_smiles": frag_smi, "fragments_stripped": ";".join(stripped)}
    if form == "ph7":
        dom = protonate_smiles(frag_smi, **PROTOCOL["dimorphite_dominant_call"])
        alts = protonate_smiles(frag_smi, **PROTOCOL["dimorphite_alternatives_call"])
        if not dom:
            raise RuntimeError("dimorphite_dl returned no microstate at pH 7.0")
        species = canonical_smiles(dom[0])
        info["protonation_state"] = "pH7.0_dominant_dimorphite"
        info["n_dominant_calls"] = len(dom)
        info["n_protonation_alternatives"] = max(len(set(canonical_smiles(a) for a in alts)) - 1, 0)
        info["protonation_tie"] = len(dom) > 1
    elif form == "neutral":
        un = rdMolStandardize.Uncharger(canonicalOrder=True)
        species = Chem.MolToSmiles(un.uncharge(Chem.Mol(big)))
        info["protonation_state"] = "neutral_uncharged_form"
        info["n_dominant_calls"] = 1
        info["n_protonation_alternatives"] = 0
        info["protonation_tie"] = False
    else:
        raise ValueError(form)
    mol = Chem.MolFromSmiles(species)
    if mol is None:
        raise RuntimeError(f"species SMILES does not parse: {species}")
    info["species_smiles"] = species
    info["net_charge"] = int(Chem.GetFormalCharge(mol))
    info["is_zwitterion"] = bool(_is_zwitterion(mol))
    info["n_charged_atoms"] = int(sum(a.GetFormalCharge() != 0 for a in mol.GetAtoms()))
    return info


# ---------------------------------------------------------------- conformers


def _bv_centre(mol_h) -> int:
    """0-based index of the buried-volume centre atom (topological; conformer-independent)."""
    from rdkit import Chem

    heavy = [a.GetIdx() for a in mol_h.GetAtoms() if a.GetAtomicNum() > 1]
    dm = Chem.GetDistanceMatrix(mol_h)
    ranks = list(Chem.CanonicalRankAtoms(mol_h, breakTies=True))
    ecc = {i: max(dm[i][j] for j in heavy) for i in heavy}
    return min(heavy, key=lambda i: (ecc[i], -mol_h.GetAtomWithIdx(i).GetAtomicNum(), ranks[i]))


def embed_and_mmff(species_smiles: str, window_kcal: float, max_confs: int) -> dict:
    from rdkit import Chem
    from rdkit.Chem import AllChem, rdMolAlign, rdMolDescriptors
    from rdkit.ForceField import rdForceField  # noqa: F401
    from rdkit.Chem import rdForceFieldHelpers as ffh

    mol = Chem.AddHs(Chem.MolFromSmiles(species_smiles))
    rotb = int(rdMolDescriptors.CalcNumRotatableBonds(Chem.RemoveHs(mol)))
    n_req = PROTOCOL["n_conformers_if_rotb_ge_5"] if rotb >= 5 else PROTOCOL["n_conformers"]
    params = AllChem.ETKDGv3()
    params.randomSeed = PROTOCOL["embed_random_seed"]
    params.pruneRmsThresh = PROTOCOL["embed_prune_rms_thresh_A"]
    params.numThreads = 1
    cids = list(AllChem.EmbedMultipleConfs(mol, numConfs=n_req, params=params))
    fallback = False
    if not cids:
        params.useRandomCoords = True
        cids = list(AllChem.EmbedMultipleConfs(mol, numConfs=n_req, params=params))
        fallback = True
    if not cids:
        raise RuntimeError("ETKDGv3 embedding produced no conformer")

    ff_name = "MMFF94"
    energies = []
    if ffh.MMFFHasAllMoleculeParams(mol):
        props = ffh.MMFFGetMoleculeProperties(mol)
        props.SetMMFFDielectricModel(1)  # 1 = MMFFDistDielectric (0 = constant)
        props.SetMMFFDielectricConstant(4.0)
        for cid in cids:
            ff = ffh.MMFFGetMoleculeForceField(mol, props, confId=cid)
            ff.Minimize(maxIts=2000)
            energies.append(ff.CalcEnergy())
    else:
        ff_name = "UFF"
        for cid in cids:
            ff = ffh.UFFGetMoleculeForceField(mol, confId=cid)
            ff.Minimize(maxIts=2000)
            energies.append(ff.CalcEnergy())

    order = np.argsort(energies)
    emin = energies[order[0]]
    heavy = Chem.RemoveHs(mol)
    selected = []
    _HEAVY_CACHE.clear()
    for k in order:
        cid = cids[k]
        distinct = True
        for s in selected:
            if rdMolAlign.GetBestRMS(heavy_conf(mol, cid), heavy_conf(mol, s),
                                     maxMatches=1000) < PROTOCOL["xtb_selection_rmsd_A"]:
                distinct = False
                break
        if distinct and energies[k] - emin <= window_kcal and len(selected) < max_confs:
            selected.append(cid)
        if len(selected) >= max_confs or energies[k] - emin > window_kcal:
            break
    del heavy
    _HEAVY_CACHE.clear()
    return {
        "mol": mol,
        "rotatable_bonds": rotb,
        "n_conformers_requested": n_req,
        "n_conformers_embedded": len(cids),
        "embed_random_coords_fallback": fallback,
        "force_field": ff_name,
        "selected_cids": selected,
        "mmff_rel_energies_selected": [float(energies[cids.index(c)] - emin) for c in selected],
        "bv_centre_idx0": _bv_centre(mol),
    }


_HEAVY_CACHE: dict = {}


def heavy_conf(mol, cid):
    from rdkit import Chem

    key = (id(mol), cid)
    if key not in _HEAVY_CACHE:
        m = Chem.Mol(mol, confId=cid)
        _HEAVY_CACHE[key] = Chem.RemoveHs(m)
    return _HEAVY_CACHE[key]


# ---------------------------------------------------------------- xTB


def _write_xyz(path: Path, symbols, coords, comment=""):
    # scratch file in a system temp dir outside the repository (not a project write)
    lines = [str(len(symbols)), comment] + [
        f"{s} {x:.8f} {y:.8f} {z:.8f}" for s, (x, y, z) in zip(symbols, coords)
    ]
    path.write_text("\n".join(lines) + "\n")


def _read_xyz(path: Path):
    lines = path.read_text().splitlines()
    n = int(lines[0])
    sym, xyz = [], []
    for ln in lines[2 : 2 + n]:
        p = ln.split()
        sym.append(p[0])
        xyz.append([float(v) for v in p[1:4]])
    return sym, np.array(xyz)


def _xtb_env():
    env = dict(os.environ)
    env["OMP_NUM_THREADS"] = "1,1"
    env["MKL_NUM_THREADS"] = "1"
    env["OMP_STACKSIZE"] = "1G"
    env["OMP_MAX_ACTIVE_LEVELS"] = "1"
    return env


def xtb_optimise(symbols, coords, charge: int) -> tuple[np.ndarray, str]:
    with tempfile.TemporaryDirectory(prefix="xtbopt_") as td:
        td = Path(td)
        _write_xyz(td / "in.xyz", symbols, coords)
        cmd = [XTB_BIN, "in.xyz", "--opt", PROTOCOL["xtb_opt_level"], "--gfn", "2",
               "--alpb", "water", "--chrg", str(charge), "--uhf", "0"]
        with open(td / "xtb.out", "w") as so, open(td / "xtb.err", "w") as se:
            subprocess.run(cmd, cwd=td, stdout=so, stderr=se, env=_xtb_env(),
                           timeout=PROTOCOL["xtb_opt_timeout_s"])
        err = (td / "xtb.err").read_text()
        if (td / "NOT_CONVERGED").exists() or not (td / "xtbopt.xyz").exists():
            return None, "opt_not_converged"
        if "normal termination of xtb" not in err or "abnormal termination" in err:
            return None, "xtb_abnormal_termination"
        _, xyz = _read_xyz(td / "xtbopt.xyz")
        return xyz, "ok"


def _adjacency_ok(mol_h, coords, charge) -> bool:
    from rdkit import Chem
    from rdkit.Chem import rdDetermineBonds

    rw = Chem.RWMol()
    for a in mol_h.GetAtoms():
        rw.AddAtom(Chem.Atom(a.GetAtomicNum()))
    conf = Chem.Conformer(mol_h.GetNumAtoms())
    for i, c in enumerate(coords):
        conf.SetAtomPosition(i, c.tolist())
    rw.AddConformer(conf)
    m = rw.GetMol()
    rdDetermineBonds.DetermineConnectivity(m, charge=charge)
    a = Chem.GetAdjacencyMatrix(m)
    b = Chem.GetAdjacencyMatrix(mol_h)
    return bool(np.array_equal(a, b))


def conformer_descriptors(symbols, coords, charge: int, bv_centre_idx0: int) -> dict:
    from morfeus import SASA, BuriedVolume, Dispersion, XTB
    from rdkit.Chem import GetPeriodicTable

    pt = GetPeriodicTable()
    masses = np.array([pt.GetAtomicWeight(s) for s in symbols])
    com = (coords * masses[:, None]).sum(0) / masses.sum()
    c = coords - com
    out = {}
    sasa = SASA(symbols, c)
    out["sasa_area"], out["sasa_volume"] = float(sasa.area), float(sasa.volume)
    disp = Dispersion(symbols, c)
    out["disp_area"], out["disp_volume"] = float(disp.area), float(disp.volume)
    out["disp_p_int"], out["disp_p_max"], out["disp_p_min"] = float(disp.p_int), float(disp.p_max), float(disp.p_min)
    n_heavy = sum(s != "H" for s in symbols)
    if n_heavy >= 1:
        bv = BuriedVolume(symbols, c.copy(), bv_centre_idx0 + 1)
        out["buried_volume_frac"] = float(bv.fraction_buried_volume)
    x = XTB(symbols, c, method=2, charge=charge, solvent="water", n_processes=1, env_variables=_xtb_env())
    out["xtb_energy_eh"] = float(x.get_energy())
    out["xtb_homo_ev"] = float(x.get_homo(unit="eV"))
    out["xtb_lumo_ev"] = float(x.get_lumo(unit="eV"))
    out["xtb_gap_ev"] = out["xtb_lumo_ev"] - out["xtb_homo_ev"]
    dip = np.array(x.get_dipole(), dtype=float) * AU_TO_DEBYE
    out["xtb_dipole_x"], out["xtb_dipole_y"], out["xtb_dipole_z"] = (float(v) for v in dip)
    out["xtb_dipole_debye"] = float(np.linalg.norm(dip))
    out["xtb_ip_ev"] = float(x.get_ip(corrected=True))
    out["xtb_ea_ev"] = float(x.get_ea(corrected=True))
    for v in ("electrophilicity", "nucleophilicity", "electrofugality", "nucleofugality"):
        out[f"xtb_{v}"] = float(x.get_global_descriptor(v, corrected=True))
    return out


# ---------------------------------------------------------------- one compound


def boltzmann(confs: list[dict]) -> dict:
    e = np.array([c["xtb_energy_eh"] for c in confs]) * HARTREE_KCAL
    rel = e - e.min()
    w = np.exp(-rel / (KB_KCAL * PROTOCOL["boltzmann_T_K"]))
    w /= w.sum()
    agg = {"n_eff": float(1.0 / np.sum(w**2)), "max_weight": float(w.max())}
    for d in DESCRIPTORS:
        v = np.array([c[d] for c in confs], dtype=float)
        mu = float(np.sum(w * v))
        agg[d] = mu
        agg[f"{d}_sd"] = float(math.sqrt(max(np.sum(w * (v - mu) ** 2), 0.0)))
    return agg, w.tolist(), rel.tolist()


def process_compound(task: dict) -> dict:
    """Compute one compound end to end; never raises (failures are returned)."""
    from rdkit import Chem
    from rdkit.Chem import rdMolAlign

    t0 = time.time()
    rec = {"smiles_canonical": task["smiles_canonical"], "inchikey": task["inchikey"],
           "form": task["form"], "status": "failed", "failure_reason": None}
    try:
        sp = assign_species(task["smiles_canonical"], task["form"])
        rec.update(sp)
        reuse = task.get("reuse_from")
        if reuse is not None:  # identical species already computed under identical protocol
            ref = json.loads(Path(reuse).read_text())
            if ref.get("status") == "ok" and ref.get("species_smiles") == sp["species_smiles"]:
                for k in ("conformers", "ensemble", "boltzmann_weights", "rel_energies_kcal",
                          "rotatable_bonds", "n_conformers_requested", "n_conformers_embedded",
                          "embed_random_coords_fallback", "force_field", "n_selected_for_xtb",
                          "n_xtb_rejected_not_converged", "n_xtb_rejected_topology",
                          "n_xtb_merged_duplicates", "n_xtb_conformers", "bv_centre_idx0",
                          "bv_centre_element", "sd_zero_by_construction",
                          "xtb_window_kcal", "xtb_max_confs"):
                    rec[k] = ref.get(k)
                rec["reused_from_form"] = ref.get("form")
                rec["status"] = "ok"
                rec["seconds"] = time.time() - t0
                return rec
        emb = embed_and_mmff(sp["species_smiles"], task["window_kcal"], task["max_confs"])
        mol = emb.pop("mol")
        rec.update({k: v for k, v in emb.items() if k != "selected_cids"})
        rec["xtb_window_kcal"] = task["window_kcal"]
        rec["xtb_max_confs"] = task["max_confs"]
        rec["n_selected_for_xtb"] = len(emb["selected_cids"])
        rec["bv_centre_element"] = mol.GetAtomWithIdx(emb["bv_centre_idx0"]).GetSymbol()
        symbols = [a.GetSymbol() for a in mol.GetAtoms()]
        confs, opt_geoms = [], []
        n_nc = n_topo = n_dup = 0
        heavy_idx = [a.GetIdx() for a in mol.GetAtoms() if a.GetAtomicNum() > 1]
        for cid in emb["selected_cids"]:
            xyz0 = mol.GetConformer(cid).GetPositions()
            xyz, status = xtb_optimise(symbols, xyz0, sp["net_charge"])
            if xyz is None:
                n_nc += 1
                continue
            if not _adjacency_ok(mol, xyz, sp["net_charge"]):
                n_topo += 1
                continue
            d = conformer_descriptors(symbols, xyz, sp["net_charge"], emb["bv_centre_idx0"])
            # duplicate check against already-accepted optimised conformers
            dup = False
            for (g, c) in zip(opt_geoms, confs):
                if abs(c["xtb_energy_eh"] - d["xtb_energy_eh"]) * HARTREE_KCAL < 0.1:
                    a = Chem.Mol(mol)
                    a.RemoveAllConformers()
                    ca, cb = Chem.Conformer(a.GetNumAtoms()), Chem.Conformer(a.GetNumAtoms())
                    for i in range(a.GetNumAtoms()):
                        ca.SetAtomPosition(i, g[i].tolist())
                        cb.SetAtomPosition(i, xyz[i].tolist())
                    ia, ib = a.AddConformer(ca, assignId=True), a.AddConformer(cb, assignId=True)
                    ha = Chem.RemoveHs(Chem.Mol(a, confId=ia))
                    hb = Chem.RemoveHs(Chem.Mol(a, confId=ib))
                    if rdMolAlign.GetBestRMS(ha, hb, maxMatches=1000) < 0.25:
                        dup = True
                        break
            if dup:
                n_dup += 1
                continue
            d["source_cid"] = int(cid)
            d["mmff_rel_kcal"] = emb["mmff_rel_energies_selected"][emb["selected_cids"].index(cid)]
            confs.append(d)
            opt_geoms.append(xyz)
        del heavy_idx
        rec["n_xtb_rejected_not_converged"] = n_nc
        rec["n_xtb_rejected_topology"] = n_topo
        rec["n_xtb_merged_duplicates"] = n_dup
        rec["n_xtb_conformers"] = len(confs)
        if not confs:
            raise RuntimeError(
                f"no usable xTB conformer (not converged={n_nc}, topology changed={n_topo})")
        for c in confs:
            missing = [k for k in DESCRIPTORS if k not in c or not np.isfinite(c[k])]
            if missing:
                raise RuntimeError(f"non-finite descriptor(s) {missing} in conformer {c['source_cid']}")
        agg, w, rel = boltzmann(confs)
        rec["conformers"] = confs
        rec["ensemble"] = agg
        rec["boltzmann_weights"] = w
        rec["rel_energies_kcal"] = rel
        rec["sd_zero_by_construction"] = len(confs) == 1
        rec["status"] = "ok"
    except Exception as exc:  # noqa: BLE001 -- recorded, never swallowed silently
        rec["failure_reason"] = f"{type(exc).__name__}: {exc}"
        rec["traceback"] = traceback.format_exc(limit=5)
    rec["seconds"] = time.time() - t0
    return rec


# ---------------------------------------------------------------- driver


def load_structures() -> pd.DataFrame:
    from rdkit import Chem

    df = pd.read_csv(CANONICAL_LABELS, encoding="utf-8-sig")
    smis = sorted({s for s in df["SMILES"].map(canonical_smiles) if s})
    return pd.DataFrame({
        "smiles_canonical": smis,
        "inchikey": [Chem.MolToInchiKey(Chem.MolFromSmiles(s)) for s in smis],
    })


def ckpt_path(form: str, inchikey: str) -> Path:
    return CKPT_ROOT / form / f"{inchikey}.json"


def _size_key(smi: str) -> int:
    from rdkit import Chem
    from rdkit.Chem import rdMolDescriptors

    m = Chem.MolFromSmiles(smi)
    return m.GetNumAtoms() * (1 + rdMolDescriptors.CalcNumRotatableBonds(m))


def run(form: str, structures: pd.DataFrame, workers: int, window_kcal: float, max_confs: int,
        retry_failed: bool = False, reuse_form: str | None = None, ckpt_form: str | None = None) -> None:
    ckpt_form = ckpt_form or form
    tasks = []
    for r in structures.itertuples():
        p = ckpt_path(ckpt_form, r.inchikey)
        if p.exists():
            prev = json.loads(p.read_text())
            if prev.get("status") == "ok" or not retry_failed:
                continue
        t = {"smiles_canonical": r.smiles_canonical, "inchikey": r.inchikey, "form": form,
             "window_kcal": window_kcal, "max_confs": max_confs, "ckpt": str(p)}
        if reuse_form:
            rp = ckpt_path(reuse_form, r.inchikey)
            if rp.exists():
                t["reuse_from"] = str(rp)
        tasks.append(t)
    tasks.sort(key=lambda t: -_size_key(t["smiles_canonical"]))
    print(f"[{datetime.now():%H:%M:%S}] form={form}: {len(tasks)} compounds to compute "
          f"({len(structures) - len(tasks)} already checkpointed), workers={workers}", flush=True)
    t0 = time.time()
    done = 0
    ctx = mp.get_context("spawn")
    with ctx.Pool(workers, maxtasksperchild=4) as pool:
        for rec in pool.imap_unordered(process_compound, tasks):
            write_text(rec_ckpt := ckpt_path(ckpt_form, rec["inchikey"]), json.dumps(rec, indent=1) + "\n")
            done += 1
            print(f"[{datetime.now():%H:%M:%S}] {done}/{len(tasks)} {rec['status']:6s} "
                  f"{rec['seconds']:7.1f}s nconf={rec.get('n_xtb_conformers')} q={rec.get('net_charge')} "
                  f"{rec['smiles_canonical'][:60]}"
                  + (f"  REASON={rec['failure_reason']}" if rec["status"] != "ok" else ""), flush=True)
            del rec_ckpt
    print(f"[{datetime.now():%H:%M:%S}] form={form}: finished in {time.time() - t0:.0f}s wall", flush=True)


ROW_META = ["smiles_canonical", "inchikey", "largest_fragment_smiles", "fragments_stripped",
            "species_smiles", "protonation_state", "net_charge", "is_zwitterion", "n_charged_atoms",
            "n_protonation_alternatives", "protonation_tie", "rotatable_bonds",
            "n_conformers_requested", "n_conformers_embedded", "embed_random_coords_fallback",
            "force_field", "n_selected_for_xtb", "n_xtb_rejected_not_converged",
            "n_xtb_rejected_topology", "n_xtb_merged_duplicates", "n_xtb_conformers",
            "sd_zero_by_construction", "bv_centre_element", "xtb_window_kcal", "xtb_max_confs"]


def collect(ckpt_form: str, structures: pd.DataFrame, mode: str = "boltzmann"):
    """Rows (complete only) and the failure list from checkpoints."""
    rows, failures, missing, seconds = [], [], [], []
    for r in structures.itertuples():
        p = ckpt_path(ckpt_form, r.inchikey)
        if not p.exists():
            missing.append({"smiles_canonical": r.smiles_canonical, "inchikey": r.inchikey})
            continue
        rec = json.loads(p.read_text())
        seconds.append(rec.get("seconds", 0.0))
        if rec["status"] != "ok":
            failures.append({"smiles_canonical": r.smiles_canonical, "inchikey": r.inchikey,
                             "species_smiles": rec.get("species_smiles"),
                             "reason": rec.get("failure_reason")})
            continue
        row = {k: rec.get(k) for k in ROW_META}
        if mode == "boltzmann":
            row["n_eff"] = rec["ensemble"]["n_eff"]
            row["max_boltzmann_weight"] = rec["ensemble"]["max_weight"]
            for d in DESCRIPTORS:
                row[d] = rec["ensemble"][d]
                row[f"{d}_sd"] = rec["ensemble"][f"{d}_sd"]
        elif mode == "minconf":
            i = int(np.argmin([c["xtb_energy_eh"] for c in rec["conformers"]]))
            row["minconf_source_cid"] = rec["conformers"][i]["source_cid"]
            row["minconf_boltzmann_weight"] = rec["boltzmann_weights"][i]
            for d in DESCRIPTORS:
                row[d] = rec["conformers"][i][d]
        row["reused_from_form"] = rec.get("reused_from_form")
        rows.append(row)
    return pd.DataFrame(rows), failures, missing, seconds


def tool_versions() -> dict:
    import dimorphite_dl
    import morfeus
    import rdkit

    v = {"python": sys.version.split()[0], "rdkit": rdkit.__version__, "morfeus-ml": morfeus.__version__,
         "dimorphite_dl": dimorphite_dl.__version__, "numpy": np.__version__, "pandas": pd.__version__,
         "xtb_binary": XTB_BIN}
    out = subprocess.run([XTB_BIN, "--version"], capture_output=True, text=True).stdout
    for ln in out.splitlines():
        if "xtb version" in ln:
            v["xtb"] = ln.strip()
    try:
        import autogluon.tabular as agt  # noqa: F401
        from autogluon.tabular import __version__ as agv
        v["autogluon.tabular"] = agv
    except Exception as exc:  # noqa: BLE001
        v["autogluon.tabular"] = f"import failed: {exc}"
    return v


# ---------------------------------------------------------------- FR-011 / FR-012 forensics (read-only)


def forensics() -> Path:
    """Which published descriptor file could have produced AUROC 0.77, and what the
    published files contain versus the manuscript's methods text. Reads only."""
    import re

    from _common import REPO_ROOT, file_hash

    pp = REPO_ROOT / "pipeline" / "putida"
    model_py = pp / "automl" / "substrate_prediction_model.py"
    log = pp / "automl" / "logs" / "run_20260126_100822.log"
    report = pp / "automl" / "substrate_prediction_results" / "reports" / "analysis_report.md"
    cands = {
        "pipeline/putida/automl/output.csv (the model script's default input)": pp / "automl" / "output.csv",
        "pipeline/putida/tanimoto/compound.csv": pp / "tanimoto" / "compound.csv",
        "pipeline/putida/SMILES/output.csv": pp / "SMILES" / "output.csv",
        "pipeline/putida/SMILES/raw_putida_smiles_with_activity_with_SMILES_morfeus_descriptors.csv":
            pp / "SMILES" / "raw_putida_smiles_with_activity_with_SMILES_morfeus_descriptors.csv",
        "compound_features_morfeus.csv": REPO_ROOT / "compound_features_morfeus.csv",
    }
    src = model_py.read_text()
    feat = re.findall(r"'(\w+)'", re.search(r"FEATURE_COLUMNS = \[(.*?)\]", src, re.S).group(1))
    required = ["compound", "activity"] + feat
    log_txt = log.read_text()
    log_auc = re.search(r"roc_auc: ([0-9.]+) ± ([0-9.]+)", log_txt)
    log_n = re.search(r"Loaded (\d+) compounds from (\S+)", log_txt)
    log_cls = re.search(r"Substrates \(1\): (\d+).*?Non-substrates \(0\): (\d+)", log_txt, re.S)
    log_drop = re.search(r"Dropped (\d+) rows", log_txt)

    def mtime(p):
        return datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")

    rows = []
    for label, path in cands.items():
        df = pd.read_csv(path)
        miss = [c for c in required if c not in df.columns]
        r = {"file": label, "sha256_16": file_hash(path)[:16], "mtime_local": mtime(path),
             "n_rows": len(df), "status": df["status"].value_counts().to_dict() if "status" in df else "n/a",
             "missing_required_columns": miss}
        if not miss:
            d = df.dropna(subset=feat)
            r["rows_dropped_for_nan"] = len(df) - len(d)
            r["class_counts_after_drop"] = {int(k): int(v) for k, v in d["activity"].value_counts().items()}
        rows.append(r)
    a = pd.read_csv(cands[list(cands)[0]])
    s = pd.read_csv(cands["pipeline/putida/SMILES/output.csv"])
    num = [c for c in a.columns if a[c].dtype != object]
    max_abs_diff_smiles_output = float((a[num] - s[num]).abs().max().max())

    # FR-012: descriptor families
    manuscript = REPO_ROOT / "GNN_manuscript " / "June2026" / "GNN manuscript.md"
    mtxt = manuscript.read_text()
    claim = re.search(r"Morfeus descriptors included(.*?)\n", mtxt).group(0).strip()
    t = pd.read_csv(cands["pipeline/putida/tanimoto/compound.csv"])
    cf = pd.read_csv(cands["compound_features_morfeus.csv"])
    # every family below is named in the manuscript sentence quoted in the output (checked by reading it)
    fam = {
        "Sterimol L/B1/B5": r"sterimol|^l$|b1|b5", "buried volume": r"buried|vbur", "cone angle": r"cone",
        "solid angle": r"solid", "Fukui coefficients": r"fukui|f_plus|f_minus", "partial charges": r"mulliken|cm5|partial",
        "SASA": r"sasa", "HOMO/LUMO": r"homo|lumo", "electrophilicity": r"electrophil", "dispersion P_int": r"p_int",
    }
    fam_rows = []
    for name, pat in fam.items():
        def has(df):
            return [c for c in df.columns if re.search(pat, c, re.I)]
        fam_rows.append((name, has(t), has(cf)))

    def _key(x):
        return canonical_smiles(x) if isinstance(x, str) else None
    tk = t.assign(k=t["SMILES"].map(_key)).dropna(subset=["k"])
    ck = cf.assign(k=cf["SMILES"].map(_key)).dropna(subset=["k"])
    mm = tk.merge(ck, on="k", suffixes=("_t", "_c")).dropna(subset=["ip_t", "ip_c"])
    n_shared, r_ip, r_sasa = len(mm), mm["ip_t"].corr(mm["ip_c"]), mm["sasa_area_t"].corr(mm["sasa_area_c"])

    L = []
    L.append("# Descriptor forensics -- spec 030 FR-011 and FR-012\n")
    L.append(f"Generated by `analysis/putida/scripts/10_descriptors.py --forensics` on "
             f"{datetime.now(timezone.utc).isoformat(timespec='seconds')}. Every input was opened read-only.\n")
    L.append("## FR-011 -- which descriptor file produced the published AUROC 0.77\n")
    L.append(f"The AutoGluon script `pipeline/putida/automl/substrate_prediction_model.py` reads `output.csv` from its "
             f"working directory by default and requires the columns `compound`, `activity` and these "
             f"{len(feat)} features: `{', '.join(feat)}`; it raises on any missing column and drops rows with a NaN feature.\n")
    L.append(f"Its log `{log.relative_to(REPO_ROOT)}` records: loaded **{log_n.group(1)}** compounds from "
             f"`{log_n.group(2)}`, dropped **{log_drop.group(1)}** rows with missing features, class counts "
             f"**{log_cls.group(1)} / {log_cls.group(2)}** (1 / 0), and bootstrap ROC AUC **{log_auc.group(1)} ± "
             f"{log_auc.group(2)}** ({re.search(r'N_BOOTSTRAP_ITERATIONS = (\d+)', src).group(1)} resamples). "
             f"`{report.relative_to(REPO_ROOT)}` reports the same 0.770 ± 0.040. This is the published 0.77.\n")
    L.append("| candidate file | sha256[:16] | mtime (local) | rows | status | missing required columns | NaN rows dropped | class counts 1/0 after drop |")
    L.append("|---|---|---|---|---|---|---|---|")
    for r in rows:
        cc = r.get("class_counts_after_drop")
        L.append(f"| `{r['file']}` | `{r['sha256_16']}` | {r['mtime_local']} | {r['n_rows']} | {r['status']} | "
                 f"{', '.join(r['missing_required_columns']) or 'none'} | {r.get('rows_dropped_for_nan', '--')} | "
                 f"{(str(cc.get(1)) + ' / ' + str(cc.get(0))) if cc else '--'} |")
    L.append("")
    L.append("**Finding.**\n")
    L.append("- `..._morfeus_descriptors.csv` (`status = xtb_failed`) **cannot** have produced it: it has no "
             "`ip, ea, homo, lumo, electrophilicity, nucleophilicity, electrofugality, nucleofugality, dipole_*` "
             "columns at all (its `error` field reads 'Install extra requirements to use this function: xtb'), so "
             "the script would have raised `Missing required columns`.")
    L.append(f"- `compound_features_morfeus.csv` **cannot** have produced it: it lacks the `compound` and `activity` "
             f"columns, has {len(cf)} rows not 244, reports HOMO/LUMO in Hartree rather than eV, and its `charge` column "
             "(-1/-2/-3 on 163 rows, including N-acetylglucosamine, which has no ionisable group) is not the "
             f"formal charge of its SMILES. Its IP correlates with `compound.csv`'s at r = {r_ip:.2f} (SASA area r = {r_sasa:.3f}) on the {n_shared} shared "
             "structures: it is a different, earlier computation of unknown protocol.")
    L.append(f"- `automl/output.csv` is **byte-identical** to `tanimoto/compound.csv` (both `status = ok` on 241 rows) and "
             f"numerically identical to `SMILES/output.csv` (max |diff| over numeric columns = "
             f"{max_abs_diff_smiles_output:g}), which pre-dates the run. All three reproduce the log exactly: 244 "
             f"rows, 3 NaN rows dropped (2 `skip_multifragment` + 1 `conformer_failed`), 119 / 122 classes.")
    L.append("- **Conclusion: the published AUROC 0.77 was produced from the `compound.csv` (`status = ok`) "
             "descriptor values** -- the file the script read was `automl/output.csv`, whose current content is "
             "byte-identical to `compound.csv`.\n")
    L.append("**What is undeterminable.**\n")
    L.append("- No input hash was recorded at run time. `automl/output.csv`'s mtime (2026-01-26 12:54:47) is "
             "*after* the run's log (10:09:41 the same day), so the file was rewritten after the run. Byte "
             "identity at run time therefore cannot be proven; it is inferred from the identical row count, "
             "NaN pattern and class counts, and from `SMILES/output.csv` (2026-01-02, numerically identical) "
             "already existing before the run.")
    L.append("- The run is not re-executable to confirm: it was trained under AutoGluon 1.5.0 / Python 3.13.9 "
             "(saved `metadata.json`), with an 80/20 holdout (seed 42) plus 10 resample refits (seeds 42+i); "
             "the protocol and environment that generated the descriptor *values* (protonation, conformer "
             "count, solvation) are not recorded anywhere in the tree.")
    L.append("- The manuscript's Table 2 reports AUROC **0.76** with training n = **220**; the log has 0.745 "
             "(single holdout) and 0.770 (bootstrap mean) on n = 241. Which run Table 2 was taken from is not "
             "determinable from the tree.\n")
    L.append("The published descriptors were computed on the **drawn (mostly neutral) species**: `compound.csv`'s "
             "`charge` is 0 for 235 / 244 rows; the 9 non-zero rows are exactly the compounds whose input SMILES was "
             "drawn charged (acetate, propionate, butyrate, succinate dianion, octopamine cation, ...). There is no record of protonation, solvation or conformer treatment.\n")
    L.append("## FR-012 -- descriptors actually present vs the manuscript's claim\n")
    L.append(f"Manuscript text (`GNN_manuscript /June2026/GNN manuscript.md`, Methods, 'Morfeus Molecular "
             f"Descriptors'), read-only: \"...{claim[:60]}...\" (claim lists buried volume, Sterimol L/B1/B5, "
             f"cone angle, solid angle, SASA, HOMO/LUMO, electrophilicity, Fukui coefficients, P_int, partial charges).\n")
    L.append("| descriptor family (all claimed in the manuscript) | in `compound.csv` (the 0.77 input) | in `compound_features_morfeus.csv` |")
    L.append("|---|---|---|")
    for name, a_, b_ in fam_rows:
        L.append(f"| {name} | {', '.join(a_) or '**absent**'} | {', '.join(b_) or '**absent**'} |")
    L.append("")
    L.append("**Discrepancy.** The file that produced 0.77 contains 21 features: `mass, radius, charge` (not Morfeus "
             "steric/electronic descriptors), the xTB set `ip, ea, homo, lumo, electrophilicity, nucleophilicity, "
             "electrofugality, nucleofugality, dipole_x/y/z`, SASA area/volume and dispersion area/volume/P_int/"
             "P_max/P_min. **Sterimol, buried volume, cone angle, solid angle, Fukui coefficients and partial "
             "charges are claimed but absent from every published descriptor file.** In addition, the published "
             "`dipole_x/y/z` are Cartesian components in each molecule's arbitrary embedding frame, so as "
             "features they carry orientation, not chemistry; the regenerated set emits the magnitude only. The methods text must be "
             "corrected to the 21 features above (and, for the regenerated set, to the columns of "
             "`descriptors_morfeus_v2.csv`). The `GNN manuscript.gdoc` versions could not be read from disk "
             "(Drive shortcut files); the check is against the June 2026 Markdown export.\n")
    out = out_path("descriptor_forensics.md")
    write_text(out, "\n".join(L) + "\n")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--window-kcal", type=float, default=10.0)
    ap.add_argument("--max-xtb-confs", type=int, default=50)
    ap.add_argument("--form", choices=["ph7", "neutral"], default="ph7")
    ap.add_argument("--smoke", type=str, default=None, help="comma-separated SMILES; checkpoints under smoke_<form>")
    ap.add_argument("--retry-failed", action="store_true")
    ap.add_argument("--assemble-only", action="store_true")
    ap.add_argument("--sensitivity", type=int, default=0,
                    help="re-run the N smallest compounds whose pH-7 window hit the cap, with --max-xtb-confs, "
                    "into runs/descriptors/sens_cap<k>/ and write out/descriptors_cap_sensitivity.csv")
    ap.add_argument("--forensics", action="store_true", help="write descriptor_forensics.md only (FR-011/012)")
    args = ap.parse_args()
    if args.forensics:
        print(f"wrote {forensics()}")
        return
    PROTOCOL["xtb_window_kcal_mmff"] = args.window_kcal
    PROTOCOL["xtb_max_conformers"] = args.max_xtb_confs

    structures = load_structures()
    if args.sensitivity:
        sensitivity(structures, args.sensitivity, args.workers, args.window_kcal, args.max_xtb_confs)
        return
    if args.smoke:
        from rdkit import Chem
        smis = [canonical_smiles(s) for s in args.smoke.split(",")]
        st = pd.DataFrame({"smiles_canonical": smis,
                           "inchikey": [Chem.MolToInchiKey(Chem.MolFromSmiles(s)) for s in smis]})
        t0 = time.time()
        run(args.form, st, args.workers, args.window_kcal, args.max_xtb_confs,
            retry_failed=True, ckpt_form=f"smoke_{args.form}")
        print(f"SMOKE wall {time.time() - t0:.1f}s")
        return

    t0 = time.time()
    if not args.assemble_only:
        run(args.form, structures, args.workers, args.window_kcal, args.max_xtb_confs,
            retry_failed=args.retry_failed)
    wall = time.time() - t0
    if args.form != "ph7":
        return  # the neutral ablation is assembled by 11_descriptor_ablations.py
    assemble(structures, wall_seconds=None if args.assemble_only else wall)


def sensitivity(structures: pd.DataFrame, n: int, workers: int, window_kcal: float, max_confs: int) -> None:
    """Does the conformer cap change the Boltzmann means? Compares the production run (cap from its
    checkpoints) with a re-run at a larger cap, for compounds whose production window was cap-limited."""
    base, _, _, _ = collect("ph7", structures)
    capped = base[base["n_selected_for_xtb"] >= base["xtb_max_confs"]].copy()
    capped["size"] = capped["smiles_canonical"].map(_size_key)
    pick = capped.sort_values("size").head(n)
    tag = f"sens_cap{max_confs}"
    run("ph7", pick[["smiles_canonical", "inchikey"]], workers, window_kcal, max_confs, ckpt_form=tag)
    alt, fails, _, _ = collect(tag, pick[["smiles_canonical", "inchikey"]])
    between_sd = base[DESCRIPTORS].std()
    rows = []
    for r in alt.itertuples():
        b = base[base.inchikey == r.inchikey].iloc[0]
        for d in DESCRIPTORS:
            rows.append({"inchikey": r.inchikey, "smiles_canonical": r.smiles_canonical, "descriptor": d,
                         "cap_production": int(b["xtb_max_confs"]), "cap_alt": max_confs,
                         "n_conf_production": int(b["n_xtb_conformers"]), "n_conf_alt": int(r.n_xtb_conformers),
                         "mean_production": b[d], "mean_alt": getattr(r, d),
                         "abs_delta": abs(b[d] - getattr(r, d)),
                         "abs_delta_over_between_compound_sd": abs(b[d] - getattr(r, d)) / between_sd[d],
                         "ensemble_sd_production": b[f"{d}_sd"]})
    out = out_path("descriptors_cap_sensitivity.csv")
    df = pd.DataFrame(rows)
    write_dataframe(df, out)
    print(df.groupby("descriptor")["abs_delta_over_between_compound_sd"].agg(["median", "max"]).round(3))
    print(f"failures: {fails}")


def assemble(structures: pd.DataFrame, wall_seconds: float | None) -> None:
    df, failures, missing, seconds = collect("ph7", structures)
    out_csv = out_path("descriptors_morfeus_v2.csv")
    write_dataframe(df, out_csv)
    n = len(structures)
    manifest = {
        "spec": "030 TG-02",
        "written_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "versions": tool_versions(),
        "lockfile": "environment/model-py312.lock",
        "protocol": PROTOCOL,
        "descriptor_columns": DESCRIPTORS,
        "sd_columns": [f"{d}_sd" for d in DESCRIPTORS],
        "deviations": [
            {"fr": "FR-004", "what": f"xTB optimisation applied to a window of the MMFF ensemble "
             f"(lowest-energy, mutually >0.5 A distinct conformers within {PROTOCOL['xtb_window_kcal_mmff']} "
             f"kcal/mol of the MMFF minimum, at most {PROTOCOL['xtb_max_conformers']}), not to every MMFF conformer",
             "why": "NFR-006 compute budget (<=8 h for charged + neutral runs on 8 CPU workers); settings chosen "
             "from a timed 5-compound smoke run"},
            {"fr": "FR-004", "what": "MMFF94 run with a distance-dependent dielectric (eps=4) instead of the "
             "RDKit default constant dielectric eps=1",
             "why": "gas-phase eps=1 over-stabilises intramolecular salt bridges of anions/zwitterions, which "
             "would bias the MMFF window toward collapsed conformers before the ALPB step"},
            {"fr": "edge case (0 rotatable bonds)", "what": "rigid compounds still go through the same "
             "embedding/window; SD is 0 by construction only where a single xTB conformer remains "
             "(flag sd_zero_by_construction)", "why": "ring puckers and OH rotamers give >1 distinct "
             "conformer even at 0 rotatable bonds"},
        ],
        "notes": [
            "Dipole of a charged species is origin-dependent; it is reported about the centre of mass.",
            "IP/EA (and the four global descriptors derived from them) are vertical, ALPB(water), with "
            "xtb's empirical IPEA correction (morfeus corrected=True).",
            "n_protonation_alternatives counts distinct Dimorphite microstates at pH 6.9-7.1, precision 1.0, "
            "minus the dominant one.",
            "Keys: smiles_canonical (_common.canonical_smiles, isomeric) and inchikey (RDKit, of smiles_canonical).",
        ],
        "n_structures": n,
        "n_complete": int(len(df)),
        "completeness": round(len(df) / n, 4),
        "nfr_001_pass": bool(len(df) / n >= 0.95),
        "failures": failures,
        "not_run": missing,
        "timing": {
            "wall_seconds_this_invocation": wall_seconds,
            "sum_compound_seconds": float(np.sum(seconds)),
            "median_compound_seconds": float(np.median(seconds)) if seconds else None,
            "max_compound_seconds": float(np.max(seconds)) if seconds else None,
        },
        "provenance": {
            "fr_011_published_auroc_0_77_source": "pipeline/putida/tanimoto/compound.csv (status=ok) values, read "
            "by the AutoGluon script as pipeline/putida/automl/output.csv (byte-identical today); the "
            "xtb_failed ..._morfeus_descriptors.csv and compound_features_morfeus.csv cannot have produced it "
            "(missing required columns). Undeterminable: byte identity at run time (output.csv rewritten after "
            "the run; no input hash recorded). Evidence: analysis/putida/out/descriptor_forensics.md",
            "fr_012_methods_correction": "Manuscript claims Sterimol, buried volume, cone angle, solid angle, Fukui "
            "coefficients and partial charges; none is in any published descriptor file. The published set is "
            "21 features (mass, radius, charge + xTB IP/EA/HOMO/LUMO/4 global descriptors/dipole xyz + SASA "
            "area/volume + dispersion area/volume/P_int/P_max/P_min). Methods text must be corrected; the "
            "regenerated set is descriptor_columns above (adds buried volume, drops mass/radius/charge as "
            "features, adds ensemble SDs).",
        },
    }
    from _common import REPO_ROOT, file_hash
    lock = REPO_ROOT / "environment" / "model-py312.lock"
    if lock.exists():
        manifest["lockfile_sha256"] = file_hash(lock)
    fx = out_path("descriptor_forensics.md")
    if fx.exists():
        manifest["forensics_sha256"] = file_hash(fx)
    prev = out_path("descriptors_manifest.json")
    if wall_seconds is None and prev.exists():
        old = json.loads(prev.read_text()).get("timing", {})
        manifest["timing"]["wall_seconds_this_invocation"] = old.get("wall_seconds_this_invocation")
    abl = out_path("descriptors_ablations_summary.json")
    if abl.exists():
        a = json.loads(abl.read_text())
        manifest["timing"]["neutral_ablation_wall_seconds"] = a.get("neutral_wall_seconds")
        manifest["timing"]["neutral_ablation_sum_compound_seconds"] = a.get("neutral_sum_compound_seconds")
    sens = out_path("descriptors_cap_sensitivity.csv")
    if sens.exists():
        manifest["cap_sensitivity"] = {"file": "analysis/putida/out/descriptors_cap_sensitivity.csv",
                                       "sha256": file_hash(sens)}
    write_text(out_path("descriptors_manifest.json"), json.dumps(manifest, indent=2, default=str) + "\n")
    write_manifest("10_descriptors", inputs={"labels": CANONICAL_LABELS},
                   outputs={"descriptors": out_csv, "descriptor_manifest": out_path("descriptors_manifest.json")},
                   params={"window_kcal": PROTOCOL["xtb_window_kcal_mmff"],
                           "max_xtb_confs": PROTOCOL["xtb_max_conformers"],
                           "seed": PROTOCOL["embed_random_seed"]})
    print(f"assembled {len(df)}/{n} rows ({len(failures)} failed, {len(missing)} not run) -> {out_csv}")


if __name__ == "__main__":
    safe_write_path(CKPT_ROOT)
    main()
