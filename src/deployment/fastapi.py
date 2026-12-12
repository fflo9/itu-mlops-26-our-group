from fastapi import FastAPI, Query, Request
from fastapi.responses import Response
from contextlib import asynccontextmanager
import urllib.error
import urllib.request
from pathlib import Path
import json
from src.deployment.serve_model_locally import start_scoring_server
from src.deployment.drift_detection import load_baseline_stats, detect_drift, load_inference_logs

port = 5001
upstream_port = 5002
upstream_host = "127.0.0.1"
artifact_dir = "artifacts"
inference_log_path = artifact_dir + "/inference_log.json"
drift_default_days = 7
export_dir = "models/model"
model_path = export_dir
scoring_proc = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Manage the lifecycle of the MLflow scoring server alongside the FastAPI
    application.

    Start the scoring server when the application starts and terminate it
    when the application shuts down.
    """
    global scoring_proc
    scoring_proc = start_scoring_server()
    try:
        yield
    finally:
        if scoring_proc is not None and scoring_proc.poll() is None:
            scoring_proc.terminate()
            scoring_proc.wait(timeout=5)

app = FastAPI(lifespan=lifespan, docs_url=None, openapi_url=None, redoc_url=None)

def _upstream_health():
    """Return the scoring server's /health status code, None if unreachable."""
    try:
        with urllib.request.urlopen(
            f"http://{upstream_host}:{upstream_port}/health",
            timeout=1.0,
        ) as resp:
            return resp.status
    except urllib.error.HTTPError as e:
        return e.code
    except (urllib.error.URLError, TimeoutError, OSError):
        return None

@app.get("/health")
def health():
    """JSON response indicating whether the scoring service is healty, starting or encountered an error."""
    if scoring_proc is not None and scoring_proc.poll() is not None:
        return Response(content='{"status": "error"}', status_code=503, media_type="application/json")
    if _upstream_health() == 200:
        return Response(content='{"status": "ok"}', media_type="application/json")
    return Response(content='{"status": "loading"}', status_code=503, media_type="application/json")

@app.get("/version")
def version():
    """Return version metadata for the model currently being served."""
    version_file = Path(model_path) / "version.json"
    if version_file.exists():
        with open(version_file) as f:
            return json.load(f)
    return {"model_version": "unknown", "trained_at": None}

@app.post("/invocations")
@app.post("/infer")
async def invocations(request: Request):
    """Forward prediction requests to the upstream MLflow scoring server and return its response to the client."""
    body = await request.body()
    req = urllib.request.Request(
        f"http://{upstream_host}:{upstream_port}/invocations",
        data=body,
        headers={"Content-Type": request.headers.get("content-type", "application/json")},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            return Response(
                content=resp.read(),
                status_code=resp.status,
                media_type=resp.headers.get("content-type", "application/json"),
            )
    except urllib.error.HTTPError as e:
        return Response(
            content=e.read(),
            status_code=e.code,
            media_type=e.headers.get("content-type", "application/json"),
        )
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        return Response(
            content=json.dumps({"status": "error", "detail": str(e)}),
            status_code=502,
            media_type="application/json",
        )

@app.get("/drift")
def drift(days: int = Query(default=drift_default_days, ge=1)):
    """Run data drift detection using inference requests logged by the MLflow scoring server."""
    logs = load_inference_logs(inference_log_path)
    try:
        baseline = load_baseline_stats()
    except (FileNotFoundError, ValueError) as e:
        print(f"Failed to load the baseline stats: {e}")
        return Response(content=json.dumps({"status": "error", "detail": str(e)}), status_code = 503, media_type="application/json",)
    return detect_drift(logs, days=days, baseline_stats=baseline)