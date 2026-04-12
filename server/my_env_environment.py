# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the BSD-style license found in the
# LICENSE file in the root directory of this source tree.

"""
Git Conflict Environment Implementation.
Wrapped in the default MyEnvironment class to seamlessly integrate with the openenv CLI server.
"""

import os
import shutil
import tempfile
from uuid import uuid4

from openenv.core.env_server.interfaces import Environment
from openenv.core.env_server.types import State

# Import the renamed Git action/observation models
try:
    from ..models import MyAction, MyObservation
except ImportError:
    from models import MyAction, MyObservation

# Import your custom tasks logic (assuming tasks.py is in the server/ folder)
try:
    from .tasks import setup_easy_task, setup_medium_task, setup_hard_task, grade_state, run_cmd
except ImportError:
    from tasks import setup_easy_task, setup_medium_task, setup_hard_task, grade_state, run_cmd


class MyEnvironment(Environment):
    """
    An environment that simulates real-world Git merge conflicts.
    The agent must explore the files, resolve conflicts, and commit the results.
    """
    
    SUPPORTS_CONCURRENT_SESSIONS: bool = True

    def __init__(self, task_level: str = "easy"):
        """Initialize the Git environment and set the difficulty level."""
        self.task_level = task_level
        self.workspace = None
        self._state = None
        self._previous_score = 0.0

    def reset(self) -> MyObservation:
        """
        Create a fresh temporary directory, initialize Git, and force a merge conflict.
        """
        self._state = State(episode_id=str(uuid4()), step_count=0)
        self._previous_score = 0.0

        # Clean up old workspace if it exists to prevent memory leaks
        if self.workspace and os.path.exists(self.workspace):
            shutil.rmtree(self.workspace, ignore_errors=True)

        self.workspace = tempfile.mkdtemp()

        # Set up the Git conflict based on the difficulty level
        if self.task_level == "medium":
            setup_medium_task(self.workspace)
        elif self.task_level == "hard":
            setup_hard_task(self.workspace)
        else:
            setup_easy_task(self.workspace)

        # Initial observation is usually what 'git status' would show
        output, error = run_cmd("git status", self.workspace)

        return MyObservation(
            output=output,
            error=error,
            done=False,
            reward=0.0
        )

    def step(self, action: MyAction) -> MyObservation:  # type: ignore[override]
        """
        Execute the agent's action (either a bash command or writing to a file).
        """
        self._state.step_count += 1
        output = ""
        error = None

        # Execute Bash Command
        if action.action_type == "bash":
            if action.command:
                output, error = run_cmd(action.command, self.workspace)
            else:
                error = "Error: action_type is 'bash' but no command was provided."
        
        # Execute File Write
        elif action.action_type == "write":
            if action.file_path and action.content is not None:
                full_path = os.path.join(self.workspace, action.file_path)
                try:
                    with open(full_path, 'w', encoding='utf-8') as f:
                        f.write(action.content)
                    output = f"Successfully overwrote {action.file_path}"
                except Exception as e:
                    error = f"Failed to write file: {str(e)}"
            else:
                error = "Error: action_type is 'write' but file_path or content is missing."
        else:
            error = f"Unknown action type: {action.action_type}"

        # Grade the environment
        done, current_score = grade_state(self.workspace, self.task_level)
        
        # Calculate step reward (positive if they improved the score, 0 if no progress)
        step_reward = current_score - self._previous_score
        
        # Give a tiny 0.01 reward just for keeping the environment moving without crashing
        if step_reward == 0:
            step_reward = 0.01

        self._previous_score = current_score

        return MyObservation(
            output=output,
            error=error,
            done=done,
            reward=step_reward
        )

    @property
    def state(self) -> State:
        """Get the current environment state."""
        return self._state