# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the BSD-style license found in the
# LICENSE file in the root directory of this source tree.

"""
Data models for the My Env Environment.

Updated to handle Git Conflict resolution logic while maintaining original class names.
"""

from openenv.core.env_server.types import Action, Observation
from pydantic import Field
from typing import Optional


class MyAction(Action):
    """Action for the Git environment - executes bash or writes files."""
    
    action_type: str = Field(..., description="Must be either 'bash' or 'write'")
    command: Optional[str] = Field(default=None, description="The bash command to execute (if action_type='bash')")
    file_path: Optional[str] = Field(default=None, description="The path to the file to modify (if action_type='write')")
    content: Optional[str] = Field(default=None, description="The complete replacement text for the file (if action_type='write')")


class MyObservation(Observation):
    """Observation from the Git environment - returns terminal output."""

    output: str = Field(default="", description="The standard output of the command or a success message.")
    error: Optional[str] = Field(default=None, description="Any error messages generated during execution.")