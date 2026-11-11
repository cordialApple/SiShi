import importlib
from pathlib import Path

import pytest

pytest.importorskip("mlflow")


def test_traces_persist_despite_inherited_otlp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tracking = importlib.import_module("experiments.study_tracking")
    mlflow = importlib.import_module("mlflow")
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://127.0.0.1:9")
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_PROTOCOL", "grpc")
    monkeypatch.setenv("MLFLOW_ENABLE_OTLP_EXPORTER", "true")
    monkeypatch.setenv("MLFLOW_TRACE_ENABLE_OTLP_DUAL_EXPORT", "true")
    tracking.configure_tracking(
        f"sqlite:///{(tmp_path / 'tracking.db').as_posix()}",
        "tracking-regression",
        tmp_path / "runs",
    )
    with mlflow.start_run():
        trace_id = tracking.verify_tracing()
    assert mlflow.get_trace(trace_id) is not None
