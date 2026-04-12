# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.

import os
import subprocess
from typing import Tuple

def run_cmd(cmd: str, cwd: str) -> Tuple[str, str]:
    """Helper function to run shell commands in the workspace."""
    try:
        result = subprocess.run(
            cmd,
            cwd=cwd,
            shell=True,
            capture_output=True,
            text=True,
            check=False
        )
        # Combine stdout and stderr for a complete picture, or return separately
        return result.stdout.strip(), result.stderr.strip()
    except Exception as e:
        return "", str(e)

# ==========================================
# Task Generators
# ==========================================

def setup_easy_task(workspace: str):
    """Creates a simple 1-file Git merge conflict."""
    # Initialize Git
    run_cmd("git init", workspace)
    run_cmd('git config user.name "AI Agent"', workspace)
    run_cmd('git config user.email "ai@agent.local"', workspace)

    # 1. Create Base commit
    base_code = "def greet():\n    return 'Hello'\n"
    with open(os.path.join(workspace, "main.py"), "w") as f:
        f.write(base_code)
    run_cmd("git add main.py && git commit -m 'Initial commit'", workspace)

    # 2. Create Feature Branch
    run_cmd("git checkout -b feature-branch", workspace)
    feature_code = "def greet():\n    return 'Hello World!'\n"
    with open(os.path.join(workspace, "main.py"), "w") as f:
        f.write(feature_code)
    run_cmd("git add main.py && git commit -m 'Update greeting on feature branch'", workspace)

    # 3. Update Main Branch
    run_cmd("git checkout main", workspace)
    main_code = "def greet(name='User'):\n    return f'Hello {name}'\n"
    with open(os.path.join(workspace, "main.py"), "w") as f:
        f.write(main_code)
    run_cmd("git add main.py && git commit -m 'Update greeting on main branch'", workspace)

    # 4. Trigger Conflict
    run_cmd("git merge feature-branch", workspace)


def setup_medium_task(workspace: str):
    """Creates a multi-file merge conflict."""
    run_cmd("git init", workspace)
    run_cmd('git config user.name "AI Agent"', workspace)
    run_cmd('git config user.email "ai@agent.local"', workspace)

    # Base commit with two files
    main_base = "from utils import calc\nprint(calc(5, 5))"
    utils_base = "def calc(a, b):\n    return a + b"
    
    with open(os.path.join(workspace, "main.py"), "w") as f: f.write(main_base)
    with open(os.path.join(workspace, "utils.py"), "w") as f: f.write(utils_base)
    run_cmd("git add . && git commit -m 'Base'", workspace)

    # Feature branch changes utils
    run_cmd("git checkout -b feature", workspace)
    utils_feat = "def calc(a, b):\n    return a * b  # Changed to multiply"
    with open(os.path.join(workspace, "utils.py"), "w") as f: f.write(utils_feat)
    run_cmd("git commit -am 'Change to multiply'", workspace)

    # Main branch changes utils differently
    run_cmd("git checkout main", workspace)
    utils_main = "def calc(a, b, c=0):\n    return a + b + c"
    with open(os.path.join(workspace, "utils.py"), "w") as f: f.write(utils_main)
    run_cmd("git commit -am 'Add optional param'", workspace)

    # Trigger Conflict
    run_cmd("git merge feature", workspace)


def setup_hard_task(workspace: str):
    """Creates a conflict that requires passing a Pytest file to resolve correctly."""
    setup_easy_task(workspace) # Start with the easy conflict
    
    # Add a test file that dictates HOW the conflict must be solved
    test_code = """
from main import greet
def test_greet():
    # The merged code MUST accept a name parameter AND include the exclamation mark
    assert greet('Alice') == 'Hello Alice!'
"""
    with open(os.path.join(workspace, "test_main.py"), "w") as f:
        f.write(test_code)
    # Note: We don't commit the test file, it just sits in the directory as a guide


# ==========================================
# The Grader
# ==========================================

def grade_state(workspace: str, task_level: str) -> Tuple[bool, float]:
    """
    Evaluates the current state of the repository.
    Returns: (is_done, score)
    """
    score = 0.0
    
    # Check 1: Are the conflict markers gone?
    markers_found = False
    for root, _, files in os.walk(workspace):
        for file in files:
            if file.endswith('.py'):
                filepath = os.path.join(root, file)
                try:
                    with open(filepath, 'r') as f:
                        content = f.read()
                        if '<<<<<<< HEAD' in content or '=======' in content or '>>>>>>>' in content:
                            markers_found = True
                except Exception:
                    pass
    
    if not markers_found:
        score += 0.4  # Reward for cleaning up the code

    # Check 2: Is the python syntax valid?
    stdout, stderr = run_cmd("python -m py_compile main.py", workspace)
    syntax_valid = (stderr == "")
    if syntax_valid and not markers_found:
        score += 0.3  # Reward for writing valid code

    # Check 3: Is the Git working tree clean? (Merge completed)
    status_out, _ = run_cmd("git status", workspace)
    is_clean = "nothing to commit, working tree clean" in status_out
    if is_clean and not markers_found:
        score += 0.3  # Reward for successfully committing the merge
        
    # Check 4 (Hard mode only): Do the tests pass?
    if task_level == "hard" and score >= 0.7:
        test_out, test_err = run_cmd("pytest test_main.py", workspace)
        if "failed" in test_out.lower() or "error" in test_err.lower():
            score = 0.7 # Penalize back down if tests fail
        else:
            score = 1.0 # Perfect score if tests pass

    # Cap score at 1.0 to be safe
    score = min(1.0, score)
    
    # The episode is done if they hit 1.0, or if they successfully committed (even if code is wrong)
    done = (score == 1.0) or is_clean
    
    return done, score