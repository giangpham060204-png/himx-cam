"""Plot the marker-count sweep: error and coverage against marker count.

Reads ``results/sweep/summary.json`` and writes ``error-vs-count.png`` next to
it. Only the ``xyz`` mode is plotted: in ``xy`` mode every method collapses to
the plate plane (about 49.8 mm mean), which the summary file records.
"""

from __future__ import annotations

import json
import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "results" / "sweep"

METHODS = (("hull", "#4c72b0"), ("alpha", "#dd8452"), ("hoppe", "#55a868"))


def main():
    summary = json.loads((OUT / "summary.json").read_text(encoding="utf-8"))
    sets = summary["sets"]
    counts = [item["markers"] for item in sets]

    figure, axes = plt.subplots(1, 2, figsize=(11, 4.4))
    for name, colour in METHODS:
        means = [item["xyz"][name]["mean_mm"] for item in sets]
        cover = [item["xyz"][name]["coverage"] * 100.0 for item in sets]
        axes[0].plot(counts, means, "o-", color=colour, label=name)
        axes[1].plot(counts, cover, "o-", color=colour, label=name)

    axes[0].set_yscale("log")
    axes[0].set_ylabel("mean distance to the true surface (mm)")
    axes[0].axhline(49.8, color="#8c8c8c", linestyle="--", linewidth=1)
    axes[0].text(counts[0], 49.8, "  xy mode: every method ≈ 49.8 mm",
                 va="bottom", fontsize=8, color="#555555")

    axes[1].set_ylabel("coverage: truth points within 1 mm (%)")
    axes[1].set_ylim(0, 100)

    for axis in axes:
        axis.set_xlabel("markers")
        axis.set_xticks(counts)
        axis.set_xticklabels([f"{count}\n({label})"
                              for count, label in zip(
                                  counts, ("<100", ">100", ">200"))])
        axis.grid(True, alpha=0.3)
        axis.legend(fontsize=9)

    figure.suptitle("BodyParts3D liver: reconstruction against marker count "
                    "(xyz mode, 400 truth points)")
    figure.tight_layout(rect=(0, 0, 1, 0.93))
    path = OUT / "error-vs-count.png"
    figure.savefig(path, dpi=250)
    print(f"sweep plot: {path}")


if __name__ == "__main__":
    main()
