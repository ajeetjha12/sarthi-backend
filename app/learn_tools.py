from langchain_core.tools import tool

from app import memory


@tool
def remember(fact: str) -> str:
    """Save a lasting fact, preference or lesson about the user (name, family, work, tastes, habits, how they like you to talk, or a correction they gave). Write it as a short English sentence."""
    f = memory.add_fact(fact, "fact")
    return "Saved." if f else "Nothing to save."


@tool
def forget(fact: str) -> str:
    """Delete saved memories that contain this text, when the user asks you to forget something."""
    n = memory.delete_facts_matching(fact)
    return f"Forgot {n} item(s)."


@tool
def save_skill(name: str, instructions: str) -> str:
    """Teach yourself a new routine or skill. Use when the user says things like 'jab main good morning bolun to weather aur news batao' or 'ye karna seekh lo'. name = short skill name; instructions = clear step-by-step instructions for yourself."""
    memory.add_skill(name, instructions)
    return f"Skill '{name}' learned."


@tool
def delete_skill(name: str) -> str:
    """Remove a learned skill by name when the user asks you to stop doing it."""
    memory.delete_skill(name)
    return "Skill removed."


LEARN_TOOLS = [remember, forget, save_skill, delete_skill]
