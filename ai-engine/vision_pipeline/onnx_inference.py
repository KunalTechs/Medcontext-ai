"""ONNX Runtime Chest X-Ray inference with zero-weight deterministic fallback."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Literal, Optional

import numpy as np

CXR_PATHOLOGY_LABELS: list[str] = [
    "cardiomegaly",
    "pleural_effusion",
    "consolidation",
    "edema",
    "atelectasis",
    "pneumothorax",
]

_DEFAULT_WEIGHTS_DIR = Path(__file__).resolve().parent.parent / "weights"


@dataclass
class VisionAnalysisOutput:
    """Structured Chest X-Ray inference output (scores, embedding z_v, CAM features)."""

    findings: dict[str, float]
    embedding_256: list[float]
    m_v: int
    top_finding: str
    top_probability: float
    model_mode: Literal["onnx", "fallback"]
    feature_map: Optional[np.ndarray] = field(default=None, repr=False)
    classifier_weights: Optional[np.ndarray] = field(default=None, repr=False)


def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30.0, 30.0)))


def _l2_normalize(vec: np.ndarray) -> np.ndarray:
    norm = float(np.linalg.norm(vec))
    return (vec / norm) if norm > 1e-8 else vec


@lru_cache(maxsize=2)
def _load_onnx_session(model_path_str: str):
    import onnxruntime as ort

    opts = ort.SessionOptions()
    opts.intra_op_num_threads = int(os.getenv("ORT_INTRA_THREADS", "2"))
    return ort.InferenceSession(
        model_path_str,
        sess_options=opts,
        providers=["CPUExecutionProvider"],
    )


class CXRVisionAnalyzer:
    """Runs DenseNet121/EfficientNet-B0 ONNX inference or deterministic fallback."""

    def __init__(self, weights_dir: str | Path | None = None) -> None:
        self.weights_dir = Path(weights_dir) if weights_dir else _DEFAULT_WEIGHTS_DIR
        self.model_path = self.weights_dir / "cxr_densenet121.onnx"
        self.cls_weights_path = self.weights_dir / "cxr_classifier_weights.npy"

    @property
    def has_onnx_weights(self) -> bool:
        return self.model_path.is_file() and self.model_path.stat().st_size > 0

    def analyze(self, tensor_nchw: np.ndarray, display_rgb: np.ndarray) -> VisionAnalysisOutput:
        """Analyze preprocessed (1, 3, 224, 224) X-ray tensor and return findings + CAM inputs."""
        if self.has_onnx_weights:
            return self._run_onnx(tensor_nchw)
        return self._run_deterministic_fallback(display_rgb)

    def _run_onnx(self, tensor_nchw: np.ndarray) -> VisionAnalysisOutput:
        session = _load_onnx_session(str(self.model_path))
        input_name = session.get_inputs()[0].name
        outputs = session.run(None, {input_name: tensor_nchw})

        logits = np.asarray(outputs[0]).reshape(-1)
        probs = _sigmoid(logits[: len(CXR_PATHOLOGY_LABELS)])
        findings = {
            label: round(float(probs[i]), 4)
            for i, label in enumerate(CXR_PATHOLOGY_LABELS)
        }

        if len(outputs) >= 2 and outputs[1].size >= 256:
            emb = _l2_normalize(np.asarray(outputs[1], dtype=np.float32).reshape(-1)[:256])
        else:
            # Deterministic pad/project if exported ONNX returns only logits
            padded = np.zeros(256, dtype=np.float32)
            padded[: len(logits)] = logits[:256]
            emb = _l2_normalize(padded)

        feature_map = (
            np.asarray(outputs[2], dtype=np.float32).squeeze(0)
            if len(outputs) >= 3
            else None
        )
        cls_weights = (
            np.load(self.cls_weights_path).astype(np.float32)
            if self.cls_weights_path.is_file()
            else None
        )

        top_label = max(findings, key=findings.get)
        return VisionAnalysisOutput(
            findings=findings,
            embedding_256=emb.tolist(),
            m_v=1,
            top_finding=top_label,
            top_probability=findings[top_label],
            model_mode="onnx",
            feature_map=feature_map,
            classifier_weights=cls_weights,
        )

    @staticmethod
    def _run_deterministic_fallback(display_rgb: np.ndarray) -> VisionAnalysisOutput:
        """Zero-weight deterministic spatial proxy so pipeline & Grad-CAM work before Kaggle training."""
        gray = display_rgb[:, :, 0].astype(np.float32) / 255.0
        # Build a 7x7 spatial intensity grid (32x32 pooled blocks) as fallback CAM map
        blocks = gray.reshape(7, 32, 7, 32).mean(axis=(1, 3))

        center_density = float(blocks[2:5, 2:5].mean())
        lower_left = float(blocks[4:7, 4:7].mean())
        lower_right = float(blocks[4:7, 0:3].mean())
        upper_zone = float(blocks[0:2, :].mean())
        asymmetry = abs(lower_left - lower_right)

        raw_scores = {
            "cardiomegaly": float(np.clip(center_density * 0.65, 0.05, 0.85)),
            "pleural_effusion": float(np.clip(max(lower_left, lower_right) * 0.60, 0.05, 0.85)),
            "consolidation": float(np.clip((asymmetry + center_density) * 0.45, 0.05, 0.85)),
            "edema": float(np.clip((lower_left + lower_right) * 0.35, 0.05, 0.85)),
            "atelectasis": float(np.clip(asymmetry * 0.70 + 0.08, 0.05, 0.85)),
            "pneumothorax": float(np.clip((1.0 - upper_zone) * 0.30, 0.05, 0.85)),
        }
        findings = {k: round(v, 4) for k, v in raw_scores.items()}

        # Build deterministic 256-d embedding from pooled spatial statistics + scores
        vec = np.zeros(256, dtype=np.float32)
        vec[:49] = blocks.reshape(-1)
        vec[49 : 49 + len(CXR_PATHOLOGY_LABELS)] = [findings[k] for k in CXR_PATHOLOGY_LABELS]
        emb = _l2_normalize(vec)

        top_label = max(findings, key=findings.get)
        return VisionAnalysisOutput(
            findings=findings,
            embedding_256=emb.tolist(),
            m_v=1,
            top_finding=top_label,
            top_probability=findings[top_label],
            model_mode="fallback",
            feature_map=blocks[np.newaxis, ...].astype(np.float32),
            classifier_weights=None,
        )
