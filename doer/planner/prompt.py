from ..prompts import load_prompt

# Load prompts from text files for easier modification
SYSTEM_PROMPT = load_prompt("planner/system.txt")
PLANNER_INSTRUCTIONS = load_prompt("planner/instructions.txt")
