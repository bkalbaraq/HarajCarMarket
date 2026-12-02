"""
make_charts.py - static PNG charts for the README (docs/*.png), drawn from
the same SQL queries as the dashboard.

Usage:
    python make_charts.py
"""

import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt   # noqa: E402

import db                          # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "docs")
BLUE, GREY = "#2b6cb0", "#4a5568"


def query(name):
    conn = db.connect(read_only=True)
    with open(os.path.join(HERE, "sql", name), encoding="utf-8") as f:
        cur = conn.execute(f.read())
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def ci_bars(ax, labels, values, lows, highs, xlabel):
    y = range(len(labels))
    ax.barh(y, values, color=BLUE, alpha=0.85)
    ax.errorbar(values, y, xerr=[[v - lo for v, lo in zip(values, lows)],
                                 [hi - v for v, hi in zip(values, highs)]],
                fmt="none", ecolor=GREY, capsize=4, lw=1.5)
    ax.set_yticks(list(y), labels)
    ax.invert_yaxis()
    ax.axvline(0, color="black", lw=0.8)
    ax.set_xlabel(xlabel)
    ax.spines[["top", "right"]].set_visible(False)


def main():
    os.makedirs(OUT, exist_ok=True)

    dep = query("03_depreciation.sql")
    fig, ax = plt.subplots(figsize=(8, 4.2))
    ci_bars(ax, [r["model"] for r in dep], [r["pct_value_lost_per_year"] for r in dep],
            [r["ci_low"] for r in dep], [r["ci_high"] for r in dep], "% of value lost per year (95% CI)")
    ax.set_title("How fast each model loses value (log-linear fit, written in SQL)", loc="left")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "depreciation.png"), dpi=150)
    plt.close(fig)

    funnel = query("10_data_quality.sql")
    fig, ax = plt.subplots(figsize=(8, 4.6))
    labels = [r["step"][3:] for r in funnel]
    ax.barh(range(len(funnel)), [r["listings"] for r in funnel],
            color=[BLUE if "Clean" in r["step"] else "#a0aec0" for r in funnel])
    ax.set_yticks(range(len(funnel)), labels)
    ax.invert_yaxis()
    for i, r in enumerate(funnel):
        ax.text(r["listings"] + 8, i, f'{r["listings"]:,}', va="center", fontsize=8)
    ax.set_xlabel("listings (each counted once, at the first rule it fails)")
    ax.set_title("From 2,593 scraped ads to the analysis-ready set", loc="left")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "data_funnel.png"), dpi=150)
    plt.close(fig)

    mil = query("08_mileage_effect.sql")
    spec = [r for r in query("07_spec_premiums_json.sql") if r["attribute"] == "Trim"]
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.4))
    ci_bars(axes[0], [r["mileage_band"][3:] for r in mil], [r["pct_vs_same_model_year"] for r in mil],
            [r["ci_low"] for r in mil], [r["ci_high"] for r in mil], "% vs same model & year")
    axes[0].set_title("Mileage", loc="left")
    trim_names = {"Full option": "Full option", "Mid (": "Mid", "Standard": "Standard"}
    labels = [next(v for k, v in trim_names.items() if r["value"].startswith(k)) for r in spec]
    ci_bars(axes[1], labels, [r["pct_vs_similar_cars"] for r in spec],
            [r["ci_low"] for r in spec], [r["ci_high"] for r in spec], "% vs similar cars")
    axes[1].set_title("Trim (as stated in the ad)", loc="left")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "price_factors.png"), dpi=150)
    plt.close(fig)
    print("Saved charts to", OUT)


if __name__ == "__main__":
    main()
