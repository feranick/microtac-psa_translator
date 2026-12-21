"""Empirical Sync volume conversions, standard 50-row grid only. See docs/perspectives.md."""
from __future__ import annotations

import math

EXPONENT = {"volume": 0, "area": 1, "number": 3}
EDGES = (1408, 1184, 995.6, 837.2, 704, 592, 497.8, 418.6, 352, 296, 248.9, 209.3,
         176, 148, 124.5, 104.7, 88, 74, 62.23, 52.33, 44, 37, 31.11, 26.16, 22, 18.5,
         15.56, 13.08, 11, 9.25, 7.78, 6.54, 5.5, 4.62, 3.89, 3.27, 2.75, 2.312, 1.945,
         1.635, 1.375, 1.156, 0.972, 0.818, 0.688, 0.578, 0.486, 0.409, 0.344, 0.289, 0.243)


def center(i):
    nominal = 1408 * 2 ** (-(i + 0.5) / 4)
    return round(nominal, 1 if nominal >= 100 else 2 if nominal >= 1 else 3)


def weights(volume, basis):
    if (len(volume) != 72 or any(not math.isfinite(v) or v < 0 for v in volume)
            or any(volume[50:]) or abs(math.fsum(volume) - 100) > 0.001):
        raise ValueError("Expected 72 native volume percentages with zero tail and total 100")
    power = EXPONENT[basis]
    raw = [v / center(i)**power for i, v in enumerate(volume[:50])]
    total = math.fsum(raw)
    return [100 * x / total for x in raw]


def percentile(values, pct):
    """Invert a local cubic through four cumulative points on log diameter.

    Use log-linear interpolation if the cubic would reverse within the bin.
    This estimates a percentile, independently of FLEX's stored statistic.
    """
    passing = 100
    for i, mass in enumerate(values):
        if mass > 0 and passing - mass <= pct + 1e-10:
            fraction = max(0, min(1, (passing - pct) / mass))
            prev = values[i-1] if i else 0
            following = values[i+1] if i+1 < len(values) else 0
            # Cumulative mass from the upper edge: a*t^3 + b*t^2 + c*t.
            a = (prev + following - 2*mass) / 6
            b = (mass - prev) / 2
            c = mass - a - b
            probes = [0, 1]
            if a > 0 and 0 < -b/(3*a) < 1:
                probes.append(-b/(3*a))
            if all((3*a*t + 2*b)*t + c >= 0 for t in probes):
                lo, hi = 0, 1
                for _ in range(40):
                    t = (lo + hi) / 2
                    if ((a*t + b)*t + c)*t < fraction*mass:
                        lo = t
                    else:
                        hi = t
                fraction = (lo + hi) / 2
            return EDGES[i] * (EDGES[i+1] / EDGES[i])**fraction
        passing -= mass
    raise ValueError("Percentile outside distribution")


def _mode_limits(units):
    """Coarse to fine. Start the next mode at the first confirmed upswing."""
    limits = [(0, 100.0)]
    high = low = 0.0
    falling = False
    passing = 100.0
    for i, amount in enumerate(units):
        # FLEX appears sensitive to binary rounding when the change is 0.20.
        value = amount / 100
        if falling:
            low = min(low, value)
            if value - low > 0.2:
                if 1 <= passing <= 99:
                    limits.append((i, passing))
                falling, high = False, value
        else:
            high = max(high, value)
            if high - value > 0.2:
                falling, low = True, value
        passing -= value
    return limits + [(len(units), 0.0)]


def _width_endpoint(values, pct):
    """Invert six neighboring cumulative samples for the 16% and 84% points.

    Use a degree-five Newton interpolant in log-bin coordinates. Accept only
    monotone segments (nonnegative Bernstein coefficients of the derivative).
    """
    passing = 100
    for i, mass in enumerate(values):
        if mass > 0 and passing - mass <= pct + 1e-10:
            break
        passing -= mass
    else:
        raise ValueError("Percentile outside distribution")
    # Local cumulative mass is zero at the bin's upper edge and mass at its lower edge.
    def at(j):
        return values[j] if 0 <= j < len(values) else 0

    samples = [-at(i-2)-at(i-1), -at(i-1), 0, mass,
               mass+at(i+1), mass+at(i+1)+at(i+2)]
    differences = [samples[0]]
    for order in range(1, 6):
        samples = [(y-x)/order for x, y in zip(samples, samples[1:])]
        differences.append(samples[0])
    # Expand Newton form on nodes -2, -1, 0, 1, 2, 3 into ascending powers.
    poly = [differences[-1]]
    for j in reversed(range(5)):
        poly = [(2-j)*x + y for x, y in zip(poly+[0], [0]+poly)]
        poly[0] += differences[j]
    derivative = [(j+1)*x for j, x in enumerate(poly[1:])]
    for k in range(5):
        if sum(derivative[j]*math.comb(k,j)/math.comb(4,j) for j in range(k+1)) < 0:
            return percentile(values, pct)
    lo, hi = 0, 1
    for _ in range(40):
        t = (lo+hi)/2
        y = 0
        for coeff in reversed(poly):
            y = y*t + coeff
        if y < passing-pct:
            lo = t
        else:
            hi = t
    return EDGES[i] * (EDGES[i+1]/EDGES[i])**((lo+hi)/2)


def estimate_peaks(units):
    """Estimate per-mode statistics from rounded channel hundredths, without stored peaks."""
    limits = _mode_limits(units)
    pairs = list(zip(limits, limits[1:]))
    shares = [round((upper-lower)*10) for (_, upper), (_, lower) in pairs]
    shares[shares.index(max(shares))] += 1000 - sum(shares)
    values = [x/100 for x in units]
    peaks = []
    for ((start, upper), (stop, lower)), share in zip(pairs, shares):
        span = upper - lower
        d50 = percentile(values, lower + 0.5*span)
        d16 = _width_endpoint(values, lower + 0.16*span)
        d84 = _width_endpoint(values, lower + 0.84*span)
        peaks.append({"share_pct": share/10, "diameter_um": float(f"{d50:.5g}"),
                      "width_um": float(f"{d84-d16:.5g}"), "first_index": start, "last_index": stop-1})
    return peaks


def calculate(volume, basis):
    values = weights(volume, basis)
    units = [round(v * 100) for v in values]
    correction = 10000 - sum(units)
    largest = max(units)
    if correction and units.count(largest) > 1:
        raise ValueError("Cannot assign rounding correction to tied largest channels")
    units[units.index(largest)] += correction
    rows = []
    remaining = 10000
    for i, amount in enumerate(units):
        rows.append({"size_um": EDGES[i], "channel_pct": amount/100, "passing_pct": remaining/100,
                     "lower_edge_um": EDGES[i+1], "retained_pct": (10000-remaining+amount)/100})
        remaining -= amount
    quantiles = {f"D{p}": percentile(values, p) for p in (10, 16, 20, 30, 40, 50, 60, 70, 80, 84, 90, 95)}
    info = {"status": "calculated", "basis": basis, "correction_pct": correction/100,
            "estimated_percentiles_um": {k: float(f"{v:.5g}") for k, v in quantiles.items()},
            "estimated_sd_um": float(f"{(quantiles['D84']-quantiles['D16'])/2:.5g}"),
            "estimated_peaks": estimate_peaks(units),
            "note": "Percentiles, SD and peaks are estimates. Peak shares use the calculated basis. "
                    "Top-level statistics and peaks remain as stored."}
    if len(info["estimated_peaks"]) == 1:
        # Single-mode diameter and width are the whole-curve median and D84-D16.
        peak = info["estimated_peaks"][0]
        peak["diameter_um"] = info["estimated_percentiles_um"]["D50"]
        peak["width_um"] = float(f"{quantiles['D84']-quantiles['D16']:.5g}")
    if basis != "volume" and any(volume[35 if basis == "number" else 31:50]):
        info["warning"] = "Includes finer occupied bins than observed in the archived DATs for this basis."
    return info, rows


def apply(row, basis):
    if "standard_edges_um" in row:
        if tuple(row["standard_edges_um"]) != EDGES[:-1]:
            raise ValueError("Unsupported DAT channel edges")
    else:
        p = row["perspective"]
        if (p["progression_id"], p["upper_edge"], p["lower_edge"]) != (0, 1408, 0.243):
            raise ValueError("Expected standard 1408 to 0.243 µm perspective")
    row["projection"], row["channels"] = calculate(row["std_volume_pct"], basis)
