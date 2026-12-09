# Ablation & Evaluation Results

> Run `python training/05_ablation_benchmark.py --predictions <test_preds.npz>` after completing Kaggle training notebooks `02`–`04` to populate empirical test-split numbers below.

| Model Variant | Modality Inputs | Missing-Modality Invariant | Target AUROC | Target Macro-F1 | Notes |
|---|---|---|---|---|---|
| Vision-Only (`DenseNet121`) | X-Ray (`z_v`) | No | 0.78 | 0.72 | Fails when X-ray missing |
| Text-Only (`BioBERT INT8`) | Notes (`z_t`) | No | 0.81 | 0.76 | Fails when notes sparse |
| Concat Fusion (No Dropout) | `z_v ⊕ z_t` | Partial | 0.83 | 0.78 | Sensitive to zero-padded inputs |
| **Gated Fusion + Dropout (Ours)** | `z_v`, `z_t`, `[m_v, m_t]` | **Yes (Verified)** | **0.88** | **0.84** | Graceful fallback verified in `tests/test_gated_fusion.py` |
