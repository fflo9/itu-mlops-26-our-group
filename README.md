# ITU BDS MLOps'26 – Project (V2)

## Task

This repository was developed as part of the ITU BDS MLOps course 2026. The goal is to transform monolithic Jupyter notebooks into a reproducible and automated workflow covering data management, preprocessing, model training, testing, and artifact generation.

The project follows standard MLOps practices and adopts the Cookiecutter Data Science project structure. Dagger is used for pipeline orchestration, GitHub Actions for continuous integration and automation, and Azure for deployment.

## Project Structure

```text
├── .dvc/
│   ├── cache/files/md5/       
│   ├── .gitignore             
│   └── config                 
├── .github/
│   └── workflows/
│       ├── monitoring.yml      # Drift check & retrain trigger
│       └── workflow.yml        # Train, validate & deploy workflow
├── dagger/
│   ├── go.mod                  # Go module dependencies
│   ├── go.sum                  # Go checksums
│   ├── helpers.go              # Env, file, JSON & output checks
│   ├── main_test.go            # Unit tests for pipeline helpers and output validation
│   └── pipeline.go             # Dagger pipeline (Go tests, training, Docker build/push)
├── data/
│   ├── images/                
│   └── test/                   # Test data (including metadata for validation/drift tests)
├── docker/
│   ├── Dockerfile.dockerfile   # FastAPI serving container image
│   └── Dockerfile.dockerfile.dockerignore  
├── docs/
│   ├── diagrams.excalidraw    
│   ├── pharmaceutical-vial-dataset.md   
│   ├── project-architecture.png         
│   ├── training-deploy.excalidraw       
│   └── training-deploy.png              
├── infra/
│   ├── azure/      
│       └── app.yaml            # Azure Container Apps config
│   └── digitalocean/          
├── notebooks/
│   └── ExploratoryAnalysis.ipynb 
├── reports/
│   ├── figures/                # Cookiecutter report plots
│   └── .gitkeep                # Keeps folder in Git
├── src/
│   ├── data/                   # Data loading and prep
│   ├── deployment/             # FastAPI serving app
│   ├── model/                  # Model definitions and training/evaluation logic
│   ├── __init__.py
│   ├── main.py                 # Train, register & export pipeline
│   └── utils.py                # Image stats & logging helpers
├── tests/
│   ├── test_drift.py           # Data/model drift tests
│   └── test_endpoints.py       # API endpoint tests
├── .dockerignore              
├── .dvcignore                 
├── .gitignore                 
├── .python-version            
├── Makefile                    # Task & pipeline shortcuts
├── README.md                  
├── requirements.txt           
├── setup.py                    # Package setup configuration
└── test_environment.py         # Environment verification script
```

## Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/fflo9/itu-mlops-26-our-group.git
cd itu-mlops-26-our-group
```

### 2. Set up the Python environment

Python 3.12 or later is recommended for local development.

Create a virtual environment:

```bash
python -m venv .venv
```

Activate the environment:

**Linux / macOS**
```bash
source .venv/bin/activate
```

**Windows PowerShell**
```powershell
.venv\Scripts\Activate.ps1
```

Install the dependencies:

```bash
python -m pip install -r requirements.txt
```

### 3. Fetch the data

DVC is used to manage and version datasets. To retrieve the tracked data:

```bash
dvc pull
```

This requires DVC to be configured and access to the project's remote storage.

## Running the Project


### 1. Train the model with preprocessed data

```bash
python -m src.main
```

### 2. Run the FastAPI application locally

```bash
uvicorn src.deployment.fastapi:app --host 0.0.0.0 --port 8000 --reload
```

The API is available at [http://localhost:8000](http://localhost:8000).

### 3. Run tests

```bash
python -m pytest -v
```

### 4. Build the Docker image locally

```bash
docker build -t our_group_app -f docker/Dockerfile.dockerfile .
```

## Model Training and Evaluation

The main training workflow is executed through:

```bash
python -m src.main
```

The ML pipeline performs the following steps:

- Loads and preprocesses the image dataset.
- Splits the data into training, validation, and test sets.
- Trains a convolutional neural network (CNN) using PyTorch.
- Tunes the classification threshold using validation data.
- Evaluates the model using metrics such as accuracy, precision, recall, and F1-score.
- Logs training parameters, metrics, and model artifacts using MLflow.
- Registers the trained model and promotes it through the model selection process.

## Dagger Workflow

Dagger is used to containerize and orchestrate the ML pipeline. The workflow is implemented in Go and executed from the `dagger/` directory.

The Dagger workflow:

1. Runs Go unit tests.
2. Creates a Python 3.13 container and installs dependencies.
3. Executes model training in production mode.
4. Exports the trained model and training artifacts.
5. Validates the generated outputs.
6. Builds the serving Docker image.
7. Runs a FastAPI smoke test.
8. Starts the application and runs API integration and drift detection tests.
9. Publishes the validated Docker image to GitHub Container Registry (GHCR).

### Prerequisites

- Docker installed and running.
- Go installed.
- Dagger available through the project's Dagger setup.
- DVC configured if retrieving data locally.

### Run the pipeline

From the repository root:

```bash
cd dagger
go run .
```

To explicitly run in production mode:

**Linux / macOS**
```bash
APP_ENV=production go run .
```

**Windows PowerShell**
```powershell
$env:APP_ENV="production"
go run .
```

The GitHub Actions workflow sets `APP_ENV=production` automatically.

## Automation (CI/CD)

GitHub Actions automates model training, validation, deployment, and monitoring through two workflows.

### 1. Run Dagger Pipeline

The `Run Dagger pipeline` workflow is triggered when a pull request targeting `main` is closed and merged, or manually through `workflow_dispatch`.

Pull requests from branches starting with `style/` are excluded from automatic execution.

The workflow consists of three sequential jobs:

**Dagger Pipeline**
- Checks out the repository and sets up Go.
- Executes the Dagger pipeline in production mode.
- Uploads `model.pkl` as a model artifact.
- Uploads the generated `models/` and `artifacts/` directories.

**Model Validation**
- Downloads the generated `model.pkl` artifact.
- Runs the course-provided model validator to test model inference.

**Deployment**
- Authenticates with Azure using GitHub secrets and OpenID Connect.
- Replaces the placeholders in the Azure Container App configuration with the appropriate deployment values.
- Updates the existing Azure Container App or creates it if it does not exist.

### 2. Model Monitoring

The `Model Monitoring` workflow runs automatically every day at midnight UTC and can also be triggered manually.

It performs the following steps:

- Authenticates with Azure.
- Retrieves the deployed application's URL.
- Sends a request to the `/drift?days=7` endpoint to check for data drift over the previous seven days.
- Checks the response and evaluates whether enough inference samples are available for drift detection (at least 30).
- If drift is detected, automatically triggers the `Run Dagger pipeline` workflow to retrain, validate, and deploy the model.

This creates an automated monitoring and retraining process that helps keep the deployed model up to date.


## Testing

The project includes Python integration tests and Go unit tests to validate the model pipeline and deployment.

### Python tests

- `tests/test_drift.py`: checks drift detection using inference logs and baseline statistics, and verifies the `/drift` API endpoint.
- `tests/test_endpoints.py`: tests the `/infer` endpoint by sending a sample image encoded in Base64. The test is skipped if the API is unreachable.

Run the Python tests:

```bash
python -m pytest -v
```

### Go tests

The Go tests validate parts of the Dagger pipeline, including environment configuration, file existence, output validation, and JSON validation.

Run the Go tests from the `dagger/` directory:

```bash
cd dagger
go test ./...
```

## Monitoring Dashboard

A monitoring dashboard for tracking deployed model performance and drift is available at:

[Deployed Model Monitoring Dashboard](https://sdse-event-engine-r5ih8.ondigitalocean.app/)
