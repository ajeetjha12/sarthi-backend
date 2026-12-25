"""Background auto-learning: after each chat turn, quietly pick out durable facts about the user."""
import json

from langchain_groq import ChatGroq

from app import memory
from app.config import settings

_llm = ChatGroq(
    model=settings.groq_fast_model, api_key=settings.groq_api_key,
    temperature=0, timeout=20, max_retries=1,
)

PROMPT = (
    "You extract long-term memory from a chat between a user and their assistant Sarthi. "
    "Return ONLY a JSON array of up to 3 short strings. Include only durable, useful facts "
    "about the USER: name, family, work, city, tastes, habits, routines, goals, how they like "
    "Sarthi to talk, or corrections they gave. Skip small talk, questions, temporary things "
    "and facts about the world. If there is nothing worth saving, return []. Write each "
    "fact in English, third person, e.g. \"User's name is Ajeet\", \"User prefers casual Hinglish\"."
)


async def auto_learn(user_text: str, assistant_text: str) -> None:
    if len(user_text.strip()) < 12:
        return
    try:
        r = await _llm.ainvoke([
            ("system", PROMPT),
            ("human", f"User said: {user_text}\nSarthi replied: {assistant_text[:600]}"),
        ])
        txt = r.content if isinstance(r.content, str) else str(r.content)
        a, b = txt.find("["), txt.rfind("]")
        if a == -1 or b == -1:
            return
        for item in json.loads(txt[a:b + 1])[:3]:
            if isinstance(item, str):
                memory.add_fact(item)
    except Exception:
        pass
