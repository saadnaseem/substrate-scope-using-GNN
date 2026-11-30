#!/usr/bin/env python
"""Chemical space: PCA/MDS primary, UMAP sweep for the SI, quality metrics for every embedding,
and the growth/no-growth separation test run in full fingerprint space.

Serves: sdd/specs/029-putida-tanimoto-chemspace TG-07 (FR-034 … FR-038c, FR-036e;
CK-26 … CK-28k).

Design rules, each one guarding a silent failure found in the research pass
(``sdd/research/brief_dimensionality_reduction.md``):

* **No ``metric="jaccard"`` on counts (FR-035a).** umap-learn's jaccard binarises its input.
  The MinMax (generalised Tanimoto) distance is computed here and passed as
  ``metric="precomputed"``.
* **Informative initialisation (FR-035b).** ``init="pca"`` is incompatible with a precomputed
  metric, so every UMAP run receives the classical-MDS coordinates as an ``init=`` *array*.
* **Continuity is implemented (FR-036a).** scikit-learn ships trustworthiness only. Both are
  implemented here from Venna & Kaski's rank definitions; every k < n/2.
* **The separation test never sees an embedding (FR-036c).** PERMANOVA, PERMDISP, kNN
  accuracy and silhouette are all computed on the full-space distance matrix.
* **No z-score against a random-overlap null (FR-036e1).** LCMC is chance-corrected
  (``Q_NX(K) - K/(N-1)``, FR-036f) and reported as an effect size. Label-permutation nulls are
  used only for hypotheses the data can fail (FR-036e).
* **KNC is not reported (FR-036b):** with two classes it reduces to k=1 and carries no
  information. Recorded in the notes so its absence is not read as an omission.
* **scRNA-DR2020 is not vendored (FR-038c):** no licence, dead APIs. Its metric definitions
  are reimplemented from the published papers.
* **t-SNE is not reported (FR-035c).** The arithmetic that would govern it is stated in the
  notes anyway: perplexity n/100 = 2.3 and learning rate n/12 = 18.8 at n = 226, below the
  same authors' floor of 200; scikit-learn's ``"auto"`` gives 50.

Fingerprint for everything here: ECFP4 counts (2048, achiral), MinMax distance.

Outputs
-------
out/embeddings/<variant>_{pca,mds}.csv, out/umap_sweep/<variant>_nn<..>_md<..>_s<..>.csv
out/embedding_quality.csv   mean +/- SD over 5 seeds, every embedding incl. PCA/MDS
out/lcmc_trace.csv          chance-corrected LCMC for K = 1 … N-2, per embedding
out/lcmc_pointwise.csv      pointwise LCMC per compound at K = 10 (FR-036h)
out/shepard.csv             distance pairs (subsample) for the SI Shepard diagram
out/separation_test.json    PERMANOVA + PERMDISP + full-space kNN and silhouette with nulls
"""

from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import OUT_DIR, VARIANTS, write_dataframe, write_manifest, write_text  # noqa: E402
from _common import out_path  # noqa: E402  (ADR-034 version resolver)

FP = "ecfp4__achiral"
FP_LABEL = "ECFP4 counts (2048, achiral), MinMax (generalised Tanimoto) distance"
KS = (5, 10, 20, 50)
SEEDS = (0, 1, 2, 3, 4)
UMAP_NN = (5, 10, 15, 30, 50)
UMAP_MD = (0.0, 0.1, 0.5)
MAIN_UMAP_CELL = (15, 0.1)  # umap-learn defaults; fixed before any metric was computed
POINTWISE_K = 10
N_PERM_PERMANOVA = 9999
N_PERM_NULL = 1000
PERM_SEED = 20261011
N_TRIPLETS = 20000


# ---------------------------------------------------------------- embeddings


def classical_mds(D: np.ndarray, dims: int = 2):
    n = len(D)
    J = np.eye(n) - np.ones((n, n)) / n
    B = -0.5 * J @ (D ** 2) @ J
    w, V = np.linalg.eigh(B)
    order = np.argsort(w)[::-1]
    w, V = w[order], V[:, order]
    coords = V[:, :dims] * np.sqrt(np.maximum(w[:dims], 0))
    pos = w[w > 0].sum()
    return coords, w[:dims] / pos, w


def pca_embed(X: np.ndarray):
    from sklearn.decomposition import PCA
    p = PCA(n_components=2, svd_solver="full").fit(X)
    return p.transform(X), p.explained_variance_ratio_


def umap_embed(D: np.ndarray, init: np.ndarray, nn: int, md: float, seed: int) -> np.ndarray:
    import umap
    # scale init to a compact range, as umap's own spectral init does
    init = init - init.mean(axis=0)
    init = 10 * init / np.abs(init).max()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        reducer = umap.UMAP(n_neighbors=nn, min_dist=md, metric="precomputed",
                            init=init.astype(np.float32), random_state=seed, n_jobs=1)
        return reducer.fit_transform(D)


# ---------------------------------------------------------------- quality metrics


def ranks_from(D: np.ndarray) -> np.ndarray:
    """rank[i, j] = position of j among i's neighbours (1 = nearest), self excluded."""
    n = len(D)
    Dm = D.copy()
    np.fill_diagonal(Dm, np.inf)
    order = np.argsort(Dm, axis=1, kind="stable")
    R = np.empty((n, n), dtype=int)
    R[np.arange(n)[:, None], order] = np.arange(1, n + 1)[None, :]
    return R


def neighbour_sets(R: np.ndarray, k: int) -> np.ndarray:
    return R <= k


def trust_cont(Rh: np.ndarray, Rl: np.ndarray, k: int) -> tuple[float, float]:
    """Trustworthiness and continuity (Venna & Kaski 2001)."""
    n = len(Rh)
    Nh, Nl = neighbour_sets(Rh, k), neighbour_sets(Rl, k)
    norm = 2.0 / (n * k * (2 * n - 3 * k - 1))
    t = 1 - norm * ((Rh - k) * (Nl & ~Nh)).sum()
    c = 1 - norm * ((Rl - k) * (Nh & ~Nl)).sum()
    return float(t), float(c)


def lcmc_trace(Rh: np.ndarray, Rl: np.ndarray) -> np.ndarray:
    """Chance-corrected LCMC(K) = Q_NX(K) - K/(N-1), K = 1 … N-2 (Chen & Buja 2009)."""
    n = len(Rh)
    # co-ranking: count pairs with high rank a and low rank b; Q_NX(K) from cumulative sums
    Q = np.zeros((n, n), dtype=np.int64)
    mask = ~np.eye(n, dtype=bool)
    np.add.at(Q, (Rh[mask] - 1, Rl[mask] - 1), 1)
    C = Q.cumsum(axis=0).cumsum(axis=1)
    Ks = np.arange(1, n - 1)
    qnx = np.array([C[K - 1, K - 1] for K in Ks]) / (Ks * n)
    return qnx - Ks / (n - 1)


def lcmc_pointwise(Rh: np.ndarray, Rl: np.ndarray, K: int) -> np.ndarray:
    n = len(Rh)
    overlap = (neighbour_sets(Rh, K) & neighbour_sets(Rl, K)).sum(axis=1) / K
    return overlap - K / (n - 1)


def knn_label_accuracy(D: np.ndarray, y: np.ndarray, k: int = 5) -> float:
    R = ranks_from(D)
    nb = neighbour_sets(R, k)
    votes = (nb * y[None, :]).sum(axis=1) / k
    return float(((votes > 0.5).astype(int) == y).mean())


def triplet_accuracy(Dh: np.ndarray, Dl: np.ndarray, rng) -> float:
    n = len(Dh)
    t = rng.integers(0, n, size=(N_TRIPLETS, 3))
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 0] != t[:, 2]) & (t[:, 1] != t[:, 2])]
    a = np.sign(Dh[t[:, 0], t[:, 1]] - Dh[t[:, 0], t[:, 2]])
    b = np.sign(Dl[t[:, 0], t[:, 1]] - Dl[t[:, 0], t[:, 2]])
    keep = a != 0
    return float((a[keep] == b[keep]).mean())


def stress1(Dh: np.ndarray, Dl: np.ndarray) -> float:
    """Kruskal stress-1 with optimal linear scaling of the embedding distances."""
    iu = np.triu_indices(len(Dh), 1)
    d, e = Dh[iu], Dl[iu]
    b = (d @ e) / (e @ e)
    return float(np.sqrt(((d - b * e) ** 2).sum() / (d ** 2).sum()))


def euclid(Y: np.ndarray) -> np.ndarray:
    return np.sqrt(((Y[:, None, :] - Y[None, :, :]) ** 2).sum(-1))


def quality(Dh, Rh, Y, y, rng) -> tuple[dict, np.ndarray, np.ndarray]:
    Dl = euclid(Y)
    Rl = ranks_from(Dl)
    out = {}
    for k in KS:
        t, c = trust_cont(Rh, Rl, k)
        out[f"trustworthiness_k{k}"] = t
        out[f"continuity_k{k}"] = c
    out["neighbourhood_preservation_k5"] = float(
        (neighbour_sets(Rh, 5) & neighbour_sets(Rl, 5)).sum(axis=1).mean() / 5)
    out["knn_label_accuracy_embedding_k5"] = knn_label_accuracy(Dl, y)
    out["random_triplet_accuracy"] = triplet_accuracy(Dh, Dl, rng)
    iu = np.triu_indices(len(Dh), 1)
    out["distance_spearman"] = float(spearmanr(Dh[iu], Dl[iu]).statistic)
    out["kruskal_stress1"] = stress1(Dh, Dl)
    trace = lcmc_trace(Rh, Rl)
    out["lcmc_k10"] = float(trace[9])
    out["lcmc_max"] = float(trace.max())
    out["lcmc_argmax_K"] = int(trace.argmax() + 1)
    return out, trace, lcmc_pointwise(Rh, Rl, POINTWISE_K)


# ---------------------------------------------------------------- separation tests


def permanova(D: np.ndarray, y: np.ndarray, n_perm: int, rng) -> dict:
    n = len(y)
    D2 = D ** 2

    def pseudo_f(lab):
        sst = D2[np.triu_indices(n, 1)].sum() / n
        ssw = 0.0
        for g in (0, 1):
            idx = np.where(lab == g)[0]
            sub = D2[np.ix_(idx, idx)]
            ssw += sub[np.triu_indices(len(idx), 1)].sum() / len(idx)
        ssa = sst - ssw
        return (ssa / 1) / (ssw / (n - 2)), ssa / sst

    F, R2 = pseudo_f(y)
    null = np.array([pseudo_f(rng.permutation(y))[0] for _ in range(n_perm)])
    return dict(pseudo_F=round(float(F), 4), R2=round(float(R2), 4),
                p=float((1 + (null >= F).sum()) / (n_perm + 1)), n_perm=n_perm)


def permdisp(D: np.ndarray, y: np.ndarray, n_perm: int, rng) -> dict:
    """Distances to group centroids in PCoA space; F statistic with permutation p (Anderson 2006)."""
    n = len(D)
    J = np.eye(n) - np.ones((n, n)) / n
    B = -0.5 * J @ (D ** 2) @ J
    w, V = np.linalg.eigh(B)
    pos, neg = w > 1e-10, w < -1e-10
    Xp = V[:, pos] * np.sqrt(w[pos])
    Xn = V[:, neg] * np.sqrt(-w[neg])

    def disp(lab):
        z = np.empty(n)
        for g in (0, 1):
            idx = lab == g
            dp = ((Xp[idx] - Xp[idx].mean(0)) ** 2).sum(1)
            dn = ((Xn[idx] - Xn[idx].mean(0)) ** 2).sum(1) if Xn.shape[1] else 0
            z[idx] = np.sqrt(np.maximum(dp - dn, 0))
        return z

    def f_of(z, lab):
        m = z.mean()
        ssb = sum((lab == g).sum() * (z[lab == g].mean() - m) ** 2 for g in (0, 1))
        ssw = sum(((z[lab == g] - z[lab == g].mean()) ** 2).sum() for g in (0, 1))
        return ssb / (ssw / (n - 2))

    z = disp(y)
    F = f_of(z, y)
    null = np.array([f_of(z, rng.permutation(y)) for _ in range(n_perm)])
    return dict(F=round(float(F), 4), p=float((1 + (null >= F).sum()) / (n_perm + 1)), n_perm=n_perm,
                mean_dispersion_growth=round(float(z[y == 1].mean()), 4),
                mean_dispersion_no_growth=round(float(z[y == 0].mean()), 4))


def silhouette(D: np.ndarray, y: np.ndarray) -> float:
    from sklearn.metrics import silhouette_score
    return float(silhouette_score(D, y, metric="precomputed"))


def full_space_tests(D, y, rng) -> dict:
    knn_obs, sil_obs = knn_label_accuracy(D, y), silhouette(D, y)
    knn_null, sil_null = [], []
    for _ in range(N_PERM_NULL):
        yp = rng.permutation(y)
        knn_null.append(knn_label_accuracy(D, yp))
        sil_null.append(silhouette(D, yp))
    knn_null, sil_null = np.array(knn_null), np.array(sil_null)
    return dict(
        knn_accuracy_full_space_k5=round(knn_obs, 4),
        knn_null_mean=round(float(knn_null.mean()), 4),
        knn_null_95=round(float(np.percentile(knn_null, 95)), 4),
        knn_p=float((1 + (knn_null >= knn_obs).sum()) / (N_PERM_NULL + 1)),
        silhouette_full_space=round(sil_obs, 4),
        silhouette_null_mean=round(float(sil_null.mean()), 4),
        silhouette_null_95=round(float(np.percentile(sil_null, 95)), 4),
        silhouette_p=float((1 + (sil_null >= sil_obs).sum()) / (N_PERM_NULL + 1)),
        n_shuffles=N_PERM_NULL,
        note="label-permutation nulls; every statistic recomputed in full space inside each shuffle",
    )


# ---------------------------------------------------------------- main


def main() -> int:
    fp = np.load(out_path("fingerprints.npz"), allow_pickle=True)
    sim = np.load(out_path("similarity_minmax.npz"), allow_pickle=True)
    uidx = {k: i for i, k in enumerate(fp["inchikey"])}
    quality_rows, trace_rows, point_rows, shepard_rows, sep = [], [], [], [], {}
    outputs = {}
    for variant in VARIANTS:
        ds = pd.read_csv(out_path(f"dataset_{variant}.csv"))
        idx = np.array([uidx[k] for k in ds.inchikey])
        D = 1.0 - sim[FP][np.ix_(idx, idx)]
        np.fill_diagonal(D, 0.0)
        X = np.log1p(fp[FP][idx].astype(float))
        y = ds.activity.to_numpy()
        n = len(y)
        assert max(KS) < n / 2, "FR-036a: k must be < n/2"
        Rh = ranks_from(D)

        Y_pca, evr = pca_embed(X)
        Y_mds, mds_frac, _ = classical_mds(D)
        embeds = {"pca": [(None, Y_pca)], "mds": [(None, Y_mds)]}
        for nn in UMAP_NN:
            for md in UMAP_MD:
                embeds[f"umap_nn{nn}_md{md}"] = [(s, umap_embed(D, Y_mds, nn, md, s)) for s in SEEDS]
        for name, (Y, extra) in {"pca": (Y_pca, {"pc1_var": evr[0], "pc2_var": evr[1]}),
                                 "mds": (Y_mds, {"dim1_frac_pos_eig": mds_frac[0], "dim2_frac_pos_eig": mds_frac[1]})}.items():
            coords = pd.DataFrame(dict(inchikey=ds.inchikey, x=Y[:, 0], y=Y[:, 1], activity=y,
                                       evidence_group=ds.evidence_group))
            outputs[f"{variant}_{name}"] = write_dataframe(coords, out_path("embeddings") / f"{variant}_{name}.csv")

        for name, runs in embeds.items():
            per_seed, traces = [], []
            for s, Y in runs:
                rng = np.random.default_rng(PERM_SEED + (s or 0))
                q, trace, point = quality(D, Rh, Y, y, rng)
                per_seed.append(q)
                traces.append(trace)
                if s in (None, 0):
                    point_rows.append(pd.DataFrame(dict(variant=variant, embedding=name, inchikey=ds.inchikey,
                                                        lcmc_pointwise_k10=point, x=Y[:, 0], y=Y[:, 1],
                                                        activity=y)))
                    if name.startswith("umap"):
                        nn_, md_ = name.split("_nn")[1].split("_md")
                        write_dataframe(pd.DataFrame(dict(inchikey=ds.inchikey, x=Y[:, 0], y=Y[:, 1], activity=y)),
                                        out_path("umap_sweep") / f"{variant}_nn{nn_}_md{md_}_s0.csv")
                    if name in ("pca", "mds", f"umap_nn{MAIN_UMAP_CELL[0]}_md{MAIN_UMAP_CELL[1]}"):
                        iu = np.triu_indices(n, 1)
                        pick = np.random.default_rng(1).choice(len(iu[0]), 3000, replace=False)
                        Dl = euclid(Y)
                        shepard_rows.append(pd.DataFrame(dict(variant=variant, embedding=name,
                                                              d_full=D[iu][pick], d_embedding=Dl[iu][pick])))
            qdf = pd.DataFrame(per_seed)
            row = dict(variant=variant, embedding=name, n=n, n_seeds=len(runs),
                       deterministic=runs[0][0] is None, fingerprint=FP_LABEL)
            for c in qdf.columns:
                row[f"{c}_mean"] = round(float(qdf[c].mean()), 4)
                row[f"{c}_sd"] = round(float(qdf[c].std(ddof=1)) if len(qdf) > 1 else 0.0, 4)
            if name == "pca":
                row.update(pc1_variance_explained=round(float(evr[0]), 4), pc2_variance_explained=round(float(evr[1]), 4))
            if name == "mds":
                row.update(mds_dim1_frac_positive_eigen=round(float(mds_frac[0]), 4),
                           mds_dim2_frac_positive_eigen=round(float(mds_frac[1]), 4))
            if name.startswith("umap"):
                row.update(umap_metric="precomputed (MinMax distance)", umap_init="classical-MDS array",
                           random_states=";".join(map(str, SEEDS)),
                           main_text_cell=name == f"umap_nn{MAIN_UMAP_CELL[0]}_md{MAIN_UMAP_CELL[1]}")
            quality_rows.append(row)
            tr = np.mean(traces, axis=0)
            trace_rows.append(pd.DataFrame(dict(variant=variant, embedding=name, K=np.arange(1, n - 1), lcmc=tr)))
        print(f"{variant}: embeddings + quality done", flush=True)

        rng = np.random.default_rng(PERM_SEED)
        n_pos = int(y.sum())
        sep[variant] = dict(
            distance=FP_LABEL, computed_on="full-space distance matrix (never embedding coordinates)",
            n=n, n_growth=n_pos, n_no_growth=n - n_pos, prevalence=round(float(y.mean()), 4),
            balance_statement=(
                f"group sizes {n_pos} vs {n - n_pos} (prevalence {y.mean():.2f}). "
                + ("The design is close to balanced, where PERMANOVA is largely robust to heterogeneous "
                   "dispersion." if 0.4 <= y.mean() <= 0.6 else
                   "The design is UNBALANCED; PERMANOVA's p-value is sensitive to heterogeneous dispersion "
                   "here, so PERMDISP must be read alongside it before any location effect is claimed.")),
            permanova=permanova(D, y, N_PERM_PERMANOVA, rng),
            permdisp=permdisp(D, y, N_PERM_PERMANOVA, rng),
            permutation_seed=PERM_SEED,
            **full_space_tests(D, y, rng),
        )
        print(f"{variant}: separation tests done", flush=True)

    q = pd.DataFrame(quality_rows)
    # FR-038 promotion rule, applied mechanically
    rule = {}
    panel = ["trustworthiness_k10_mean", "continuity_k10_mean", "neighbourhood_preservation_k5_mean",
             "random_triplet_accuracy_mean", "distance_spearman_mean", "lcmc_k10_mean"]
    for v in VARIANTS:
        pca = q[(q.variant == v) & (q.embedding == "pca")].iloc[0]
        um = q[(q.variant == v) & (q.embedding == f"umap_nn{MAIN_UMAP_CELL[0]}_md{MAIN_UMAP_CELL[1]}")].iloc[0]
        gaps = {m: round(float(um[m] - pca[m]), 4) for m in panel}
        rule[v] = dict(umap_minus_pca=gaps, umap_better_by_more_than_0_02_on=[m for m, g in gaps.items() if g > 0.02],
                       decision="PCA main text, UMAP SI" if all(g <= 0.02 for g in gaps.values())
                       else "UMAP exceeds PCA by >0.02 on some metrics; PCA remains main text per FR-034, UMAP SI with this gap reported")
    traces = pd.concat(trace_rows, ignore_index=True)
    # FR-036g: dominance over a range of K'
    dom = {}
    for v in VARIANTS:
        t = traces[traces.variant == v].pivot(index="K", columns="embedding", values="lcmc")
        best = t.idxmax(axis=1)
        runs, start = [], None
        for K, b in best.items():
            if start is None or b != cur:
                if start is not None:
                    runs.append((cur, start, prev))
                cur, start = b, K
            prev = K
        runs.append((cur, start, prev))
        dom[v] = [dict(embedding=e, K_from=int(a), K_to=int(b)) for e, a, b in runs if b - a >= 4]
    notes = dict(
        knc="KNC (k-nearest-class preservation) considered and dropped: with two classes it reduces to k=1 and carries no information (FR-036b).",
        continuity_source="trustworthiness and continuity implemented in this script from Venna & Kaski's rank definitions; scikit-learn provides no continuity (FR-036a).",
        lcmc="chance-corrected LCMC = Q_NX(K) - K/(N-1) (Chen & Buja 2009); baseline K/(N-1) is the hypergeometric expectation (FR-036f).",
        no_random_overlap_z="no metric is reported as a z-score or p-value against a random-overlap null (FR-036e1).",
        tsne="t-SNE not reported. At n=226: perplexity heuristic n/100 = 2.3; learning rate n/12 = 18.8 (< the authors' floor of 200); sklearn 'auto' = 50 (FR-035c).",
        scrna_dr2020="not installed or vendored (no licence, dead APIs); metric definitions reimplemented (FR-038c).",
        glass_box_umap="not used (FR-038b).",
        pcs_as_features="no PCA component is used as a model input anywhere in Phase P (FR-038a).",
        fr038_rule=rule, lcmc_dominance=dom,
        seeds="PCA and classical MDS are deterministic (SD 0 by construction); UMAP over random_state 0-4.",
    )
    outputs.update({
        "embedding_quality": write_dataframe(q, out_path("embedding_quality.csv")),
        "lcmc_trace": write_dataframe(traces, out_path("lcmc_trace.csv")),
        "lcmc_pointwise": write_dataframe(pd.concat(point_rows), out_path("lcmc_pointwise.csv")),
        "shepard": write_dataframe(pd.concat(shepard_rows), out_path("shepard.csv")),
        "separation_test": write_text(out_path("separation_test.json"), json.dumps(sep, indent=2) + "\n"),
        "embedding_notes": write_text(out_path("embedding_notes.json"), json.dumps(notes, indent=2) + "\n"),
    })
    write_manifest("07_chemical_space", inputs={"similarity": out_path("similarity_minmax.npz")},
                   outputs=outputs, params=dict(ks=KS, seeds=SEEDS, umap_nn=UMAP_NN, umap_md=UMAP_MD,
                                                main_umap_cell=MAIN_UMAP_CELL, n_perm=N_PERM_PERMANOVA))
    cols = ["variant", "embedding", "trustworthiness_k10_mean", "continuity_k10_mean", "lcmc_k10_mean",
            "knn_label_accuracy_embedding_k5_mean", "distance_spearman_mean", "kruskal_stress1_mean"]
    print(q[q.embedding.isin(["pca", "mds", "umap_nn15_md0.1", "umap_nn5_md0.0", "umap_nn50_md0.5"])][cols].to_string(index=False))
    print(json.dumps(rule, indent=1))
    print(json.dumps(dom, indent=1))
    for v, s in sep.items():
        print(v, "PERMANOVA", s["permanova"], "PERMDISP", s["permdisp"])
        print("   kNN full", s["knn_accuracy_full_space_k5"], "null95", s["knn_null_95"], "p", s["knn_p"],
              "| silhouette", s["silhouette_full_space"], "null95", s["silhouette_null_95"], "p", s["silhouette_p"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
