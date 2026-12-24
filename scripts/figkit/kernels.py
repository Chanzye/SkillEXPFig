"""Verified scientific numerical kernels for figkit charts (zero fabrication, zero network).

All functions compute directly from supplied observations without silently inventing
sample distributions, censoring assumptions, or unverified interpolations.
"""
from __future__ import annotations

import numpy as np


def finite_vector(values, name: str = "values", minimum: int = 1) -> np.ndarray:
    x = np.asarray(values, dtype=float)
    if x.ndim != 1 or len(x) < minimum or not np.all(np.isfinite(x)):
        raise ValueError(
            f"{name} must be a finite 1-D array with >= {minimum} observations; handle missingness explicitly"
        )
    return x


def empirical_curve(values, complementary: bool = False) -> tuple[np.ndarray, np.ndarray]:
    """ECDF P(X <= x) or CCDF P(X > x). Ties are collapsed; zero values are kept."""
    x = finite_vector(values)
    knots, counts = np.unique(x, return_counts=True)
    y = np.cumsum(counts) / len(x)
    return knots, (1.0 - y) if complementary else y


def empirical_quantiles(values, probabilities) -> np.ndarray:
    """Inverse empirical CDF (order statistics) without parametric tail fitting."""
    x = np.sort(finite_vector(values))
    q = finite_vector(probabilities, "probabilities")
    if np.any((q < 0.0) | (q > 1.0)):
        raise ValueError("Quantile probabilities must lie in [0, 1]")
    return x[np.maximum(0, np.ceil(q * len(x)).astype(int) - 1)]


def binary_curves(labels, scores) -> dict:
    """Exact ROC / PR knots for score >= threshold; ties stay grouped."""
    y = finite_vector(labels, "labels", 2)
    s = finite_vector(scores, "scores", 2)
    if y.shape != s.shape or not np.all(np.isin(y, [0, 1])):
        raise ValueError("Aligned binary labels and scores are required")
    positives = int(y.sum())
    negatives = len(y) - positives
    if not positives or not negatives:
        raise ValueError("ROC and PR curves require both observed classes")
    order = np.argsort(-s, kind="stable")
    y = y[order]
    s = s[order]
    ends = np.r_[np.flatnonzero(np.diff(s)), len(s) - 1]
    tp = np.cumsum(y)[ends]
    fp = (ends + 1) - tp
    return {
        "threshold": np.r_[np.inf, s[ends]],
        "fpr": np.r_[0.0, fp / negatives],
        "tpr": np.r_[0.0, tp / positives],
        "recall": np.r_[0.0, tp / positives],
        "precision": np.r_[1.0, tp / (tp + fp)],
        "prevalence": positives / len(y),
        "n": len(y),
    }


def calibration_bins(labels, probabilities, edges) -> dict:
    """Bin binary labels against predicted probabilities; empty bins remain NaN."""
    y = finite_vector(labels, "labels")
    p = finite_vector(probabilities, "probabilities")
    b = finite_vector(edges, "edges", 2)
    if y.shape != p.shape or not np.all(np.isin(y, [0, 1])):
        raise ValueError("Aligned binary labels and probabilities are required")
    if np.any((p < 0.0) | (p > 1.0)) or b[0] != 0.0 or b[-1] != 1.0 or np.any(np.diff(b) <= 0.0):
        raise ValueError("Probability bins must increase strictly from 0 to 1")
    index = np.minimum(np.searchsorted(b, p, side="right") - 1, len(b) - 2)
    count = np.bincount(index, minlength=len(b) - 1)
    mean = np.full(len(count), np.nan)
    rate = mean.copy()
    for i in np.flatnonzero(count):
        mean[i] = p[index == i].mean()
        rate[i] = y[index == i].mean()
    return {"mean_probability": mean, "observed_rate": rate, "count": count, "edges": b}


def paired_differences(before, after, before_ids, after_ids) -> dict:
    """Align paired observations strictly by unique scalar identifiers."""
    a = finite_vector(before, "before")
    b = finite_vector(after, "after")
    ia, ib = list(before_ids), list(after_ids)
    for key in ia + ib:
        if (
            key is None
            or (isinstance(key, (float, np.floating)) and not np.isfinite(key))
            or (isinstance(key, str) and not key.strip())
        ):
            raise ValueError("Missing pair identifiers cannot establish a pair")
        hash(key)
    if len(ia) != len(a) or len(ib) != len(b) or len(set(ia)) != len(ia) or len(set(ib)) != len(ib):
        raise ValueError("Unique identifiers must accompany every observation")
    if set(ia) != set(ib):
        raise ValueError("Pair sets differ; declare a matched subset explicitly")
    mapping = dict(zip(ib, b))
    aligned = np.asarray([mapping[k] for k in ia], dtype=float)
    return {"ids": ia, "before": a, "after": aligned, "difference": aligned - a}


def performance_profile(costs, factors) -> dict:
    """Dolan-More cost-ratio performance profile on a common task set (lower cost is better)."""
    a = np.asarray(costs, dtype=float)
    tau = finite_vector(factors, "factors")
    if a.ndim != 2 or not a.shape[0] or not a.shape[1] or np.any(np.isnan(a)) or np.any(a <= 0.0):
        raise ValueError("Costs need a nonempty task x method matrix of positive values or +inf failures")
    if np.any(tau < 1.0) or np.any(np.diff(tau) < 0.0):
        raise ValueError("Factors must be sorted and >= 1")
    best = np.min(a, axis=1)
    ratios = np.full_like(a, np.inf)
    usable = np.isfinite(best)
    ratios[usable] = a[usable] / best[usable, None]
    return {
        "factors": tau,
        "fraction": (ratios[:, :, None] <= tau).mean(axis=0),
        "ratios": ratios,
        "n_tasks": a.shape[0],
        "all_failed_tasks": int((~usable).sum()),
    }


def kaplan_meier(durations, event_observed) -> dict:
    """Right-censored Kaplan-Meier survival estimate with exact risk counts."""
    t = finite_vector(durations, "durations")
    e = finite_vector(event_observed, "event_observed")
    if t.shape != e.shape or np.any(t < 0.0) or not np.all(np.isin(e, [0, 1])):
        raise ValueError("Nonnegative durations and aligned 0/1 event indicators required")
    times = np.unique(t)
    survival, at_risk, events, censored = [], [], [], []
    current = 1.0
    for time in times:
        risk = int((t >= time).sum())
        event = int(e[t == time].sum())
        current *= 1.0 - event / risk
        survival.append(current)
        at_risk.append(risk)
        events.append(event)
        censored.append(int((t == time).sum()) - event)
    return {
        "time": times,
        "survival": np.asarray(survival),
        "at_risk": np.asarray(at_risk),
        "events": np.asarray(events),
        "censored": np.asarray(censored),
    }


def waterfall_positions(start: float, deltas) -> dict:
    """Compute exact cumulative levels, bar bottoms, and heights for waterfall charts."""
    d = finite_vector(deltas, "deltas")
    s0 = float(start)
    if not np.isfinite(s0):
        raise ValueError("Finite start required")
    levels = np.r_[s0, s0 + np.cumsum(d)]
    return {"levels": levels, "bottom": np.minimum(levels[:-1], levels[1:]), "height": np.abs(d)}


def ternary_coordinates(composition) -> np.ndarray:
    """Map three nonnegative fractions summing to 1 onto the equilateral simplex."""
    a = np.asarray(composition, dtype=float)
    if a.ndim != 2 or a.shape[1] != 3 or not np.all(np.isfinite(a)) or np.any(a < 0.0) or not np.allclose(a.sum(1), 1.0):
        raise ValueError("Three nonnegative fractions per row must sum to 1")
    return np.c_[a[:, 1] + 0.5 * a[:, 2], (np.sqrt(3.0) / 2.0) * a[:, 2]]


def roofline_bound(intensity, bandwidth: float, peak_compute: float) -> np.ndarray:
    """Compute attainable roofline ceiling min(bandwidth * AI, peak_compute)."""
    x = finite_vector(intensity, "arithmetic_intensity")
    if np.any(x <= 0.0) or not np.isfinite(bandwidth) or not np.isfinite(peak_compute) or bandwidth <= 0.0 or peak_compute <= 0.0:
        raise ValueError("Positive finite intensity, bandwidth, and peak compute required")
    return np.minimum(bandwidth * x, peak_compute)


def gaussian_kde_1d(points, samples, bandwidth: float | None = None) -> np.ndarray:
    """Deterministic Gaussian KDE evaluated on `points` using Silverman's rule by default."""
    pts = finite_vector(points, "points", 2)
    arr = finite_vector(samples, "samples", 1)
    if bandwidth is None:
        std = float(np.std(arr, ddof=1)) if len(arr) > 1 else max(float(pts[-1] - pts[0]) * 0.05, 1e-6)
        iqr = float(np.subtract(*np.percentile(arr, [75, 25]))) if len(arr) > 3 else std * 1.34
        scale = min(std, iqr / 1.34) if iqr > 1e-9 else std
        bw = max(0.9 * scale * (len(arr) ** (-0.2)), (pts[-1] - pts[0]) * 0.015, 1e-6)
    else:
        bw = float(bandwidth)
        if not np.isfinite(bw) or bw <= 0.0:
            raise ValueError("bandwidth must be positive and finite")
    z = (pts[:, None] - arr[None, :]) / bw
    return np.exp(-0.5 * z * z).mean(axis=1) / (bw * np.sqrt(2.0 * np.pi))


def swarm_offsets_pt(values, scale_pt_per_unit: float, diameter_pt: float = 4.5, *, symmetric: bool = True) -> np.ndarray:
    """Deterministic greedy physical-space swarm offsets (preserves every observed value)."""
    arr = finite_vector(values, "values", 1)
    if len(arr) == 1:
        return np.zeros(1, dtype=float)
    order = np.argsort(arr)
    offsets = np.zeros(len(arr), dtype=float)
    for k, idx in enumerate(order):
        placed = order[:k]
        dy = (arr[placed] - arr[idx]) * scale_pt_per_unit
        nearby = np.abs(dy) < diameter_pt
        if not np.any(nearby):
            offsets[idx] = 0.0
            continue
        clearance = np.sqrt(np.maximum(0.0, diameter_pt**2 - dy[nearby] ** 2))
        centers = offsets[placed[nearby]]
        if symmetric:
            cands = np.r_[0.0, centers + clearance, centers - clearance]
            cands = sorted(cands, key=lambda v: (abs(v), v))
        else:
            cands = np.sort(np.r_[0.0, centers + clearance])
        for cand in cands:
            if np.all(np.abs(centers - cand) >= clearance - 1e-6):
                offsets[idx] = cand
                break
    return offsets
