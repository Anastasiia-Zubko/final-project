import logging
import os
import pickle
import time
from pathlib import Path
from typing import List

from fastapi import FastAPI
from pydantic import BaseModel, Field
from prometheus_client import Counter, Histogram, generate_latest
from starlette.responses import Response


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
LOGGER = logging.getLogger("aiops-quality-project")

REQUEST_COUNT = Counter("inference_requests_total", "Total number of inference requests")
DRIFT_COUNT = Counter("drift_detected_total", "Total number of drift detections")
LATENCY = Histogram("inference_latency_seconds", "Inference latency in seconds")

MODEL_PATH = Path(os.getenv("MODEL_PATH", Path(__file__).resolve().parents[1] / "model" / "model.pkl"))
DRIFT_THRESHOLD = float(os.getenv("DRIFT_THRESHOLD", "0.8"))


class SimpleModel:
    def __init__(self, weights: List[float], bias: float) -> None:
        self.weights = weights
        self.bias = bias

    def predict(self, features: List[float]) -> float:
        total = sum(weight * value for weight, value in zip(self.weights, features))
        return total + self.bias


class PredictRequest(BaseModel):
    features: List[float] = Field(..., min_length=3, max_length=3)


class PredictResponse(BaseModel):
    prediction: float
    drift_detected: bool
    model_version: str


def load_model() -> SimpleModel:
    if MODEL_PATH.exists():
        with MODEL_PATH.open("rb") as model_file:
            payload = pickle.load(model_file)
            return SimpleModel(weights=payload["weights"], bias=payload["bias"])
    LOGGER.warning("Model file not found at %s, using default coefficients", MODEL_PATH)
    return SimpleModel(weights=[0.5, 1.2, -0.3], bias=0.1)


MODEL = load_model()
MODEL_VERSION = os.getenv("MODEL_VERSION", "0.1.0")
app = FastAPI(title="aiops-quality-project", version=MODEL_VERSION)


def detect_drift(features: List[float]) -> bool:
    drift_detected = any(abs(value) > DRIFT_THRESHOLD for value in features)
    if drift_detected:
        DRIFT_COUNT.inc()
        LOGGER.warning("Drift detected for features=%s", features)
    return drift_detected


def predict(data: List[float]) -> float:
    return round(MODEL.predict(data), 4)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "model_version": MODEL_VERSION}


@app.get("/metrics")
def metrics() -> Response:
    return Response(generate_latest(), media_type="text/plain; version=0.0.4")


@app.post("/predict", response_model=PredictResponse)
def predict_endpoint(payload: PredictRequest) -> PredictResponse:
    REQUEST_COUNT.inc()
    start = time.perf_counter()

    LOGGER.info("Inference request received: %s", payload.features)
    prediction = predict(payload.features)
    drift_detected = detect_drift(payload.features)
    LOGGER.info("Inference response sent: prediction=%s drift=%s", prediction, drift_detected)

    LATENCY.observe(time.perf_counter() - start)
    return PredictResponse(
        prediction=prediction,
        drift_detected=drift_detected,
        model_version=MODEL_VERSION,
    )
