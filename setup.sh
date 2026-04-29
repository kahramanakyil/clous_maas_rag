#!/bin/bash
# Setup script for Clous RAG

echo "--- Clous RAG Setup Initializing ---"

# 1. Create virtual environment
if [ ! -d ".venv" ]; then
    echo "[1/4] Creating virtual environment (.venv)..."
    python -m venv .venv
else
    echo "[1/4] Virtual environment already exists."
fi

# 2. Activate virtual environment
echo "[2/4] Activating virtual environment..."
if [[ "$OSTYPE" == "msys" || "$OSTYPE" == "win32" ]]; then
    source .venv/Scripts/activate
else
    source .venv/bin/activate
fi

# 3. Install dependencies
echo "[3/4] Installing packages from requirements.txt..."
pip install --upgrade pip
pip install -r requirements.txt

# 4. Download NLP models
echo "[4/4] Downloading SpaCy language model (en_core_web_sm)..."
python -m spacy download en_core_web_sm

# Create required directories
mkdir -p uploads logs chroma_data

echo "------------------------------------------------"
echo "Setup Complete!"
echo "To start the application, run: python app.py"
echo "------------------------------------------------"
