"""Gated Multimodal Fusion MLP with strict missing-modality invariance [m_v, m_t]."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Literal, Optional

import numpy as np

from .calibration import RiskProfile, TemperatureCalibrator

_DEFAULT_WEIGHTS_DIR = Path(__file__).resolve().parent.parent / "weights"
EMBED_DIM = 256


@dataclass
class FusionOutput:
    """Fused multimodal risk output with modality contribution weights."""

    risk_profile: RiskProfile
    vision_gate: float
    text_gate: float
    modality_mask: list[int]
    model_mode: Literal["onnx", "fallback"]


def _sigmoid(x: np.ndarray | float) -> np.ndarray | float:
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30.0, 30.0)))


@lru_cache(maxsize=2)
def _load_fusion_onnx(model_path_str: str):
    import onnxruntime as ort

    opts = ort.SessionOptions()
    opts.intra_op_num_threads = int(os.getenv("ORT_INTRA_THREADS", "2"))
    return ort.InferenceSession(
        model_path_str,
        sess_options=opts,
        providers=["CPUExecutionProvider"],
    )


class GatedFusionModel:
    """Fuses vision embedding (z_v) and clinical text embedding (z_t) with masks [m_v, m_t]."""

    def __init__(
        self,
        weights_dir: str | Path | None = None,
        calibrator: Optional[TemperatureCalibrator] = None,
    ) -> None:
        self.weights_dir = Path(weights_dir) if weights_dir else _DEFAULT_WEIGHTS_DIR
        self.model_path = self.weights_dir / "gated_fusion.onnx"
        self.calibrator = calibrator or TemperatureCalibrator(
            config_path=self.weights_dir / "fusion_temperature.json"
        )

        # Deterministic fixed projection matrices for zero-weight fallback mode
        rng = np.random.default_rng(42)
        self._w_gate_v = rng.normal(0.0, 0.15, size=(EMBED_DIM,)).astype(np.float32)
        self._w_gate_t = rng.normal(0.0, 0.15, size=(EMBED_DIM,)).astype(np.float32)
        self._w_head = rng.normal(0.0, 0.25, size=(EMBED_DIM,)).astype(np.float32)

    @property
    def has_onnx_weights(self) -> bool:
        return self.model_path.is_file() and self.model_path.stat().st_size > 0

    def predict(
        self,
        z_v: Optional[list[float]],
        z_t: Optional[list[float]],
        m_v: int,
        m_t: int,
        critical_lab_count: int = 0,
        abnormal_lab_count: int = 0,
    ) -> FusionOutput:
        """Fuse available modalities while guaranteeing zero leakage from masked inputs."""
        mask_v = 1 if int(m_v) == 1 else 0
        mask_t = 1 if int(m_t) == 1 else 0

        vec_v = self._prepare_masked_vec(z_v, mask_v)
        vec_t = self._prepare_masked_vec(z_t, mask_t)

        if self.has_onnx_weights:
            logit, g_v, g_t = self._run_onnx(vec_v, vec_t, mask_v, mask_t)
            mode: Literal["onnx", "fallback"] = "onnx"
        else:
            logit, g_v, g_t = self._run_fallback(
                vec_v, vec_t, mask_v, mask_t, critical_lab_count, abnormal_lab_count
            )
            mode = "fallback"

        profile = self.calibrator.calibrate(logit)
        return FusionOutput(
            risk_profile=profile,
            vision_gate=round(float(g_v), 4),
            text_gate=round(float(g_t), 4),
            modality_mask=[mask_v, mask_t],
            model_mode=mode,
        )

    @staticmethod
    def _prepare_masked_vec(vec: Optional[list[float]], mask: int) -> np.ndarray:
        if mask == 0 or not vec:
            return np.zeros(EMBED_DIM, dtype=np.float32)
        arr = np.asarray(vec, dtype=np.float32).reshape(-1)
        if arr.shape[0] < EMBED_DIM:
            arr = np.pad(arr, (0, EMBED_DIM - arr.shape[0]))
        else:
            arr = arr[:EMBED_DIM]
        return arr * float(mask)

    def _run_onnx(
        self,
        vec_v: np.ndarray,
        vec_t: np.ndarray,
        mask_v: int,
        mask_t: int,
    ) -> tuple[float, float, float]:
        session = _load_fusion_onnx(str(self.model_path))
        input_names = {inp.name for inp in session.get_inputs()}
        feed: dict[str, np.ndarray] = {}

        if "z_v" in input_names:
            feed["z_v"] = vec_v[np.newaxis, :]
        if "z_t" in input_names:
            feed["z_t"] = vec_t[np.newaxis, :]
        if "mask" in input_names:
            feed["mask"] = np.array([[float(mask_v), float(mask_t)]], dtype=np.float32)

        outputs = session.run(None, feed)
        logit = float(np.asarray(outputs[0]).reshape(-1)[0])
        g_v = float(mask_v) if len(outputs) < 2 else float(np.asarray(outputs[1]).reshape(-1)[0]) * mask_v
        g_t = float(mask_t) if len(outputs) < 3 else float(np.asarray(outputs[2]).reshape(-1)[0]) * mask_t
        return logit, g_v, g_t

    def _run_fallback(
        self,
        vec_v: np.ndarray,
        vec_t: np.ndarray,
        mask_v: int,
        mask_t: int,
        critical_lab_count: int,
        abnormal_lab_count: int,
    ) -> tuple[float, float, float]:
        """Deterministic gated combination strictly invariant to masked modalities."""
        g_v = float(_sigmoid(float(np.dot(self._w_gate_v, vec_v)))) * mask_v
        g_t = float(_sigmoid(float(np.dot(self._w_gate_t, vec_t)))) * mask_t

        denom = g_v + g_t
        if denom > 1e-6:
            fused = (g_v * vec_v + g_t * vec_t) / denom
            neural_logit = float(np.dot(self._w_head, fused))
        else:
            neural_logit = -0.8

        # Anchor baseline risk with deterministic lab severity cues
        lab_shift = (critical_lab_count * 1.4) + (min(abnormal_lab_count, 5) * 0.25) - 0.6
        return neural_logit + lab_shift, g_v, g_t
