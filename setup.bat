@echo off
echo --- Clous RAG Setup Initializing (Windows) ---

:: 1. Create virtual environment
if not exist .venv (
    echo [1/4] Creating virtual environment (.venv)...
    python -m venv .venv
) else (
    echo [1/4] Virtual environment already exists.
)

:: 2. Activate and Install
echo [2/4] Activating virtual environment and upgrading pip...
call .venv\Scripts\activate
python -m pip install --upgrade pip

echo [3/4] Installing packages from requirements.txt...
pip install -r requirements.txt

echo [4/4] Downloading SpaCy language model (en_core_web_sm)...
python -m spacy download en_core_web_sm

:: Create required directories
if not exist uploads mkdir uploads
if not exist logs mkdir logs

echo ------------------------------------------------
echo Setup Complete!
echo To start the application, run: python app.py
echo ------------------------------------------------
pause
