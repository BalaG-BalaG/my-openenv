# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the BSD-style license found in the
# LICENSE file in the root directory of this source tree.

"""
FastAPI application for the My Env Environment.
This module creates an HTTP server that exposes the MyEnvironment
over HTTP and WebSocket endpoints, compatible with EnvClient.
Endpoints:
    - POST /reset: Reset the environment
    - POST /step: Execute an action
    - GET /state: Get current environment state
    - GET /schema: Get action/observation schemas
    - WS /ws: WebSocket endpoint for persistent sessions
Usage:
    # Development (with auto-reload):
    uvicorn server.app:app --reload --host 0.0.0.0 --port 8000
    # Production:
    uvicorn server.app:app --host 0.0.0.0 --port 8000 --workers 4
    # Or run directly:
    python -m server.app
"""

import os
import uvicorn
from openenv.core.env_server.http_server import create_app

try:
    # The Validator needs this (Package Mode)
    from ..models import MyAction, MyObservation
    from .my_env_environment import MyEnvironment
except (ImportError, ValueError, ModuleNotFoundError):
    # Hugging Face needs this (Script Mode)
    from models import MyAction, MyObservation
    from server.my_env_environment import MyEnvironment

app = create_app(
    MyEnvironment,
    MyAction,
    MyObservation,
    env_name="my_env",
    max_concurrent_envs=1,
)

def main(host: str = "0.0.0.0", port: int = 8000):
    """Entry point required by the OpenEnv multi-mode deployment validator."""
    port = int(os.environ.get("PORT", port))
    uvicorn.run(app, host=host, port=port)

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    main(port=args.port)
