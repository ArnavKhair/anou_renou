#!/bin/bash
# Double-click to start Renou with this Mac's camera. It opens in Terminal, because macOS gives camera and
# microphone access to the app that starts Renou, and Terminal is able to ask for it.
cd "$(dirname "$0")" || exit 1
if [ ! -x .venv/bin/python ]; then
  echo "Renou isn't set up on this Mac yet. See First-time setup in README.md."
  exit 1
fi
echo "Starting Renou. If macOS asks for the camera or microphone, click Allow."
.venv/bin/python app.py "$@"
