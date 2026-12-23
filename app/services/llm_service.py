from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from app.agent.prompts import MEMORY_EXTRACTION_PROMPT, SYSTEM_PROMPT
from app.core.config import settings


class LLMService:
    """Service for interacting with the Gemini LLM."""

    def __init__(self, model: str = "gemini-2.5-flash") -> None:
        self._llm = ChatGoogleGenerativeAI(
            model=model,
            google_api_key=settings.GOOGLE_API_KEY,
        )

    async def generate_reply(
        self,
        history: list[dict[str, str]],
        user_message: str,
        memories: list[str],
    ) -> str:
        """Generate a conversational reply given history, memories, and the new message."""
        if memories:
            formatted_memories = "\n".join(f"- {m}" for m in memories)
            memories_section = f"Relevant long-term memories:\n{formatted_memories}"
        else:
            memories_section = "No relevant long-term memories."

        messages = [
            SystemMessage(
                content=SYSTEM_PROMPT.format(memories_section=memories_section)
            )
        ]

        for item in history:
            role = item.get("role", "user")
            content = item.get("content", "")
            if role == "assistant":
                messages.append(AIMessage(content=content))
            else:
                messages.append(HumanMessage(content=content))

        messages.append(HumanMessage(content=user_message))

        response = await self._llm.ainvoke(messages)
        return str(response.content).strip()

    async def extract_important_memory(
        self, user_message: str, assistant_reply: str
    ) -> str | None:
        """Extract a concise long-term memory if the turn contains important user info."""
        prompt = MEMORY_EXTRACTION_PROMPT.format(
            user_message=user_message,
            assistant_reply=assistant_reply,
        )
        response = await self._llm.ainvoke([HumanMessage(content=prompt)])
        result = str(response.content).strip()
        if not result or result.upper() == "NONE":
            return None
        return result
