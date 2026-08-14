"""
Supervision Collection Overhead Analysis
==========================================
Answers R1/R2 (CIKM'26 camera-ready): "more discussion regarding
computational cost for collecting execution-derived supervision" and
"insufficient discussion of this overhead... show how offline supervision
generation scales relative to workload size."

Reports two things, both from data already on disk (no new query
execution):

  1. Exact offline collection cost. data/job.csv and data/ceb.csv store
     runtime_list = 5 repeated latency measurements per (query, hint) pair
     that were executed to build the execution-derived preference triplets.
     Summing all measured repeats gives the sequential wall-clock cost of
     the original collection pass, reported per benchmark and combined.

  2. A cost/quality dial, not just a cost number. Collection cost scales
     ~linearly with |H| (configs measured per query), since
     config_landscape_ablation.py's |H| in {2,4,8,16,32,47} sweep is a
     post-hoc subset of the SAME 47-config measured data (not a separate
     collection per |H| -- see that script's Methodology docstring). This
     lets us reuse Table 4 (results/exp2_config_landscape.csv) to show
     R2's "barrier to deployment" concern has a practitioner-facing knob:
     |H|=2 costs ~4% of full collection and still gets the best AUROC in
     that table (0.822).

Outputs:
  results/ws4_supervision_overhead.csv       -- per-benchmark totals
  results/ws4_cost_quality_table.csv         -- |H| -> cost fraction -> quality
  results/ws4_supervision_overhead.tex       -- LaTeX table for both
"""

import ast
import os

import pandas as pd

os.makedirs("results", exist_ok=True)

DATA_FILES = {"JOB": "data/job.csv", "CEB": "data/ceb.csv"}
CONFIG_LANDSCAPE_CSV = "results/exp2_config_landscape.csv"
FULL_H = 47  # retained valid configurations (paper Sec. 3.1 / Table 4)


def _load(path):
    df = pd.read_csv(path, converters={"hint_list": ast.literal_eval, "runtime_list": ast.literal_eval})
    df["n_repeats"] = df["runtime_list"].apply(len)
    df["row_total_s"] = df["runtime_list"].apply(sum)
    return df


def collection_cost_table():
    rows = []
    grand_total_s = 0.0
    grand_queries = 0
    for name, path in DATA_FILES.items():
        df = _load(path)
        n_unique_queries = df["sql"].nunique()
        n_pairs = len(df)
        total_s = df["row_total_s"].sum()
        rows.append({
            "benchmark": name,
            "unique_queries": n_unique_queries,
            "query_config_pairs": n_pairs,
            "repeats_per_pair": df["n_repeats"].mean(),
            "total_executions": int(df["n_repeats"].sum()),
            "total_exec_seconds": total_s,
            "total_exec_hours": total_s / 3600.0,
            "avg_cost_per_query_s": total_s / n_unique_queries,
        })
        grand_total_s += total_s
        grand_queries += n_unique_queries
    rows.append({
        "benchmark": "Combined",
        "unique_queries": grand_queries,
        "query_config_pairs": sum(r["query_config_pairs"] for r in rows),
        "repeats_per_pair": 5.0,
        "total_executions": sum(r["total_executions"] for r in rows),
        "total_exec_seconds": grand_total_s,
        "total_exec_hours": grand_total_s / 3600.0,
        "avg_cost_per_query_s": grand_total_s / grand_queries,
    })
    out = pd.DataFrame(rows)
    out.to_csv("results/ws4_supervision_overhead.csv", index=False)
    return out, grand_total_s


def cost_quality_table(grand_total_hours):
    landscape = pd.read_csv(CONFIG_LANDSCAPE_CSV)
    landscape["collection_cost_fraction"] = landscape["h_size"] / FULL_H
    landscape["est_collection_hours"] = landscape["collection_cost_fraction"] * grand_total_hours
    out = landscape[[
        "h_size", "collection_cost_fraction", "est_collection_hours",
        "coverage", "auroc_mean", "workload_mean", "oracle_workload_mean",
    ]].rename(columns={"h_size": "|H|"})
    out.to_csv("results/ws4_cost_quality_table.csv", index=False)
    return out


def write_latex(overhead_df, quality_df):
    with open("results/ws4_supervision_overhead.tex", "w") as f:
        f.write("% Table: supervision collection overhead (WS4)\n")
        f.write("\\begin{tabular}{lrrrr}\n\\toprule\n")
        f.write("Benchmark & Queries & Config Pairs & Total Time (h) & Avg. Cost/Query (s) \\\\\n\\midrule\n")
        for _, r in overhead_df.iterrows():
            f.write(f"{r['benchmark']} & {int(r['unique_queries'])} & {int(r['query_config_pairs'])} & "
                     f"{r['total_exec_hours']:.1f} & {r['avg_cost_per_query_s']:.1f} \\\\\n")
        f.write("\\bottomrule\n\\end{tabular}\n\n")

        f.write("% Table: collection cost vs. steering quality dial (WS4)\n")
        f.write("\\begin{tabular}{rrrrr}\n\\toprule\n")
        f.write("$|\\mathcal{H}|$ & Cost Fraction & Est. Hours & AUROC & Workload (s) \\\\\n\\midrule\n")
        for _, r in quality_df.iterrows():
            f.write(f"{int(r['|H|'])} & {r['collection_cost_fraction'] * 100:.1f}\\% & {r['est_collection_hours']:.1f} & "
                     f"{r['auroc_mean']:.3f} & {r['workload_mean']:.1f} \\\\\n")
        f.write("\\bottomrule\n\\end{tabular}\n")


def main():
    overhead_df, grand_total_s = collection_cost_table()
    grand_total_hours = grand_total_s / 3600.0
    quality_df = cost_quality_table(grand_total_hours)
    write_latex(overhead_df, quality_df)

    print("=" * 72)
    print("Supervision Collection Overhead")
    print("=" * 72)
    print(overhead_df.to_string(index=False))
    print()
    print("Cost / quality dial (existing |H| ablation reframed as collection cost):")
    print(quality_df.to_string(index=False))
    print()
    print("Wrote: results/ws4_supervision_overhead.csv")
    print("Wrote: results/ws4_cost_quality_table.csv")
    print("Wrote: results/ws4_supervision_overhead.tex")


if __name__ == "__main__":
    main()
