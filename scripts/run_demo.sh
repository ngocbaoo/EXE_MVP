#!/bin/bash
# run_demo.sh

echo "Starting Backend API on port 8787..."
cd backend
# Assume venv is activated or handled globally/within the backend run script
sh ../scripts/run_backend.sh &

echo "Starting Frontend on port 3000..."
cd ../frontend
sh ../scripts/run_frontend.sh &

echo "Demo is running. Press CTRL+C to stop."
wait
