import os

import mlflow
from mlflow.entities import MlflowExperimentLocation


def configure_tracking(uri, name, artifacts):
    for variable in (
        "OTEL_EXPORTER_OTLP_ENDPOINT",
        "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT",
        "OTEL_EXPORTER_OTLP_METRICS_ENDPOINT",
    ):
        os.environ.pop(variable, None)
    os.environ["MLFLOW_ENABLE_OTLP_EXPORTER"] = "false"
    os.environ["MLFLOW_TRACE_ENABLE_OTLP_DUAL_EXPORT"] = "false"
    mlflow.set_tracking_uri(uri)
    experiment = mlflow.get_experiment_by_name(name)
    if experiment is None:
        mlflow.create_experiment(name, artifact_location=artifacts.resolve().as_uri())
    experiment = mlflow.set_experiment(name)
    mlflow.tracing.set_destination(MlflowExperimentLocation(experiment.experiment_id))


def verify_tracing():
    with mlflow.start_span(name="trace_persistence_preflight") as span:
        span.set_inputs({"scope": "local experiment"})
        span.set_outputs({"preflight": True})
        trace_id = span.trace_id
    mlflow.flush_trace_async_logging()
    if mlflow.get_trace(trace_id) is None:
        raise RuntimeError("MLflow trace failed persistence check")
    return trace_id
