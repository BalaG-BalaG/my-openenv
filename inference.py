import os
import json
import textwrap
from openai import OpenAI

# Import your custom environment and models
from server.my_env_environment import MyEnvironment
from models import MyAction

# ==========================================
# 1. Configuration & Validation Variables
# ==========================================
# DO NOT CHANGE THESE THREE LINES (Required by judges)
API_BASE_URL = os.getenv("API_BASE_URL", "https://router.huggingface.co/v1")
MODEL_NAME = os.getenv("MODEL_NAME", "Qwen/Qwen2.5-72B-Instruct")
HF_TOKEN = os.getenv("HF_TOKEN")

# Which difficulty task to run
GIT_TASK = os.getenv("GIT_TASK", "easy")
MAX_STEPS = 15

# ==========================================
# 2. Setup the AI Agent
# ==========================================
client = OpenAI(base_url=API_BASE_URL, api_key=HF_TOKEN)

SYSTEM_PROMPT = textwrap.dedent(
    """
    You are an expert software engineer fixing a Git merge conflict.
    You must explore the repository, resolve the conflicts in the files, and complete the merge (git commit).
    
    You have two actions:
    1. 'bash': Run a terminal command (e.g., 'git status', 'cat file.py', 'git commit -am "fix"').
    2. 'write': Completely overwrite a file with new content to fix the conflict markers (<<<<<<< HEAD).
    
    IMPORTANT RULE: Always use double quotes (") for commit messages, never single quotes ('). Example: git commit -m "My message"
    
    You must reply ONLY with a valid JSON object matching this schema:
    {
      "action_type": "bash" or "write",
      "command": "your bash command here" (if bash),
      "file_path": "path/to/file" (if write),
      "content": "full replacement file content" (if write)
    }
    """
).strip()

def get_agent_action(messages):
    """Sends the conversation history to the model and parses the JSON response."""
    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=messages,
        response_format={"type": "json_object"}
    )
    raw_reply = response.choices[0].message.content
    try:
        return json.loads(raw_reply), raw_reply
    except json.JSONDecodeError:
        # Fallback if the model messes up the JSON formatting
        return {"action_type": "bash", "command": "echo 'Invalid JSON returned'"}, raw_reply

# ==========================================
# 3. The Main Execution Loop
# ==========================================
def main():
    # Initialize the environment
    env = MyEnvironment(task_level=GIT_TASK)
    obs = env.reset()
    
    # Track metrics for the judges
    rewards_history = []
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    
    print(f"[START] task={GIT_TASK} env=git_conflict model={MODEL_NAME}")
    
    # Send the first observation (the initial git status) to the AI
    messages.append({
        "role": "user", 
        "content": f"The environment is initialized. Here is the initial output:\n\n{obs.output}\n{obs.error or ''}\n\nWhat is your first action?"
    })

    # Run the loop until the agent solves it or hits the step limit
    while True:
        state = env.state
        if state.step_count >= MAX_STEPS or obs.done:
            break

        # 1. Ask the AI what to do
        action_dict, raw_reply = get_agent_action(messages)
        messages.append({"role": "assistant", "content": raw_reply})

        # 2. Format the AI's choice into our Pydantic Model
        action = MyAction(
            action_type=action_dict.get("action_type", "bash"),
            command=action_dict.get("command"),
            file_path=action_dict.get("file_path"),
            content=action_dict.get("content")
        )

        # 3. Execute the action in the environment
        obs = env.step(action)
        rewards_history.append(obs.reward)

        # 4. Log the step exactly as the judges require
        action_log_str = f"{action.action_type}({action.file_path})" if action.action_type == "write" else action.command
        print(f"[STEP] step={state.step_count} action={action_log_str} reward={obs.reward:.2f} done={str(obs.done).lower()} error={obs.error or 'null'}")

        # 5. Tell the AI what happened so it can plan its next move
        feedback = f"Output: {obs.output}\n"
        if obs.error:
            feedback += f"Error: {obs.error}\n"
        messages.append({"role": "user", "content": feedback})

    # ==========================================
    # 4. Final Logging
    # ==========================================
    # We calculate the final score by summing the rewards
    total_score = sum(rewards_history)
    
    # The judges look for this exact line to verify completion
    rewards_str = ",".join([f"{r:.2f}" for r in rewards_history])
    print(f"[END] success={str(obs.done).lower()} steps={env.state.step_count} score={total_score:.3f} rewards={rewards_str}")

if __name__ == "__main__":
    main()