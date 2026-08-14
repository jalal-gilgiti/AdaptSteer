# AdaptSteer — Datasets

Pre-built contrastive triplets used to train the AdaptSteer-C and AdaptSteer-R encoders,
plus the raw per-(query, configuration) execution logs those triplets (and every
experiment/evaluation script in `experiments/` and `evaluation/`) are derived from.

## Files

| File | Workload | Rows | Size | Description |
|------|----------|------|------|-------------|
| `triplets_JOB.csv` | JOB | 1,660 | 1.6 MB | Join Order Benchmark contrastive triplets (derived from `job.csv`) |
| `triplets_CEB.csv` | CEB | 71,002 | 76 MB | Cardinality Estimation Benchmark contrastive triplets (derived from `ceb.csv`) |
| `job.csv` | JOB | 1,913 | 16 MB | Raw execution log: one row per (query, measured configuration), 5 repeated timing runs each, across 113 unique queries and 49 hint configurations |
| `ceb.csv` | CEB | 79,493 | 787 MB | Raw execution log: same schema as `job.csv`, across 3,133 unique queries |

`job.csv`/`ceb.csv` columns: `filename`, `sql`, `hint_list` (the hint-configuration
index/indices this row's plan corresponds to), `runtime_list` (5 repeated execution
times, seconds), `plan_tree` (PostgreSQL `EXPLAIN` plan JSON). Every script under
`experiments/` and `evaluation/` reads these two files directly.

## Schema

Each row is one contrastive training triplet:

| Column | Type | Description |
|--------|------|-------------|
| `anchor` | string | SQL query text |
| `positive` | string | Hint-configuration label that ran **faster** for this query |
| `negative` | string | Hint-configuration label that ran **slower** for this query |
| `source_task` | string | Workload the triplet came from (`JOB` or `CEB`) |
| `time_diff` | float | Execution-time difference (ms) between positive and negative |

## How these were generated

The triplets were built from `job.csv`/`ceb.csv` by `data_preparation.py`:

1. For each unique SQL query, all measured hint configurations are ranked by mean execution time.
2. The fastest configuration becomes the **positive** example.
3. Configurations at least 10% slower than the positive (ε=0.10, matching the paper's stated threshold) become **negative** examples — not merely `time_diff > 0`; a config has to be a meaningfully worse choice, not just marginally slower.
4. The SQL text is the shared **anchor**.

## Usage

### Encoder training

```python
from sentence_transformers import SentenceTransformer, InputExample, losses
from torch.utils.data import DataLoader
import pandas as pd

df = pd.read_csv("data/triplets_JOB.csv")

examples = [
    InputExample(texts=[row.anchor, row.positive, row.negative])
    for _, row in df.iterrows()
]

model = SentenceTransformer("sentence-transformers/all-mpnet-base-v2")
train_loader = DataLoader(examples, shuffle=True, batch_size=16)
loss = losses.TripletLoss(model)

model.fit(
    train_objectives=[(train_loader, loss)],
    epochs=3,
    output_path="encoders/adaptsteer_c"
)
```

For full training (including Reptile meta-learning for AdaptSteer-R), use `encoder_training.py`.

## Notes

- The CEB file is large (76 MB). If storage is a concern, AdaptSteer-C can be trained on JOB triplets alone, with a small AUROC penalty (~0.3%).
- Both files are required to reproduce the Reptile meta-learning experiment (`fewshot_cross_workload_adaptation.py`).
