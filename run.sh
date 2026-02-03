#!/bin/bash
# WhatsApp API Startup Script

# Set the Python path to include local lib directory
export PYTHONPATH="./lib:$PYTHONPATH"

# Run the FastAPI application
python3 main.py
