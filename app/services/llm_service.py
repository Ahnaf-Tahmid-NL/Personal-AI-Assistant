from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from app.agent.prompts import (
    MEMORY_EXTRACTION_PROMPT,
    SYSTEM_PROMPT,
    TITLE_GENERATION_PROMPT,
)
from app.core.config import settings


class LLMService:
    """Service for interacting with the Gemini LLM."""

    def __init__(self, model: str = "gemini-3.5-flash-lite") -> None:
        self._llm = ChatGoogleGenerativeAI(
            model=model,
            google_api_key=settings.GOOGLE_API_KEY,
        )

    @staticmethod
    def _extract_text(content) -> str:
        """Normalize LangChain/Gemini response content into plain text."""
        if isinstance(content, str):
            return content.strip()
        if isinstance(content, list):
            parts: list[str] = []
            for block in content:
                if isinstance(block, str):
                    parts.append(block)
                elif isinstance(block, dict) and "text" in block:
                    parts.append(str(block["text"]))
            return "\n".join(parts).strip()
        return str(content).strip()

    async def generate_reply(
        self,
        history: list[dict[str, str]],
        user_message: str,
        memories: list[str],
        document_chunks: list[dict[str, str]] | None = None,
    ) -> str:
        """Generate a conversational reply given history, memories, documents, and the new message."""
        if memories:
            formatted_memories = "\n".join(f"- {m}" for m in memories)
            memories_section = f"Relevant long-term memories:\n{formatted_memories}"
        else:
            memories_section = "No relevant long-term memories."

        if document_chunks:
            grouped: dict[tuple[str, str], list[str]] = {}
            for c in document_chunks:
                key = (c.get("document_id", c["file_name"]), c["file_name"])
                grouped.setdefault(key, []).append(c["content"])
            formatted_docs = "\n\n".join(
                f'=== Uploaded File: "{file_name}" ===\n'
                + "\n\n".join(parts)
                for (_, file_name), parts in grouped.items()
            )
            documents_section = formatted_docs
        else:
            documents_section = "No uploaded document content for this message."

        messages = [
            SystemMessage(
                content=SYSTEM_PROMPT.format(
                    memories_section=memories_section,
                    documents_section=documents_section,
                )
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
        return self._extract_text(response.content)

    async def extract_important_memory(
        self,
        user_message: str,
        assistant_reply: str,
        existing_memories: list[str] | None = None,
    ) -> str | None:
        """Extract a concise NEW long-term memory if not already stored."""
        if existing_memories:
            formatted_existing = "\n".join(f"- {m}" for m in existing_memories)
        else:
            formatted_existing = "None"

        prompt = MEMORY_EXTRACTION_PROMPT.format(
            existing_memories=formatted_existing,
            user_message=user_message,
            assistant_reply=assistant_reply,
        )
        response = await self._llm.ainvoke([HumanMessage(content=prompt)])
        result = self._extract_text(response.content)
        if not result or result.upper() == "NONE":
            return None
        return result

    async def generate_title(self, user_message: str) -> str:
        """Generate a concise conversation title from the first user prompt."""
        prompt = TITLE_GENERATION_PROMPT.format(user_message=user_message)
        response = await self._llm.ainvoke([HumanMessage(content=prompt)])
        result = self._extract_text(response.content)
        title = result.strip().strip('"\'').rstrip(".")
        if not title:
            fallback = user_message.strip()[:40]
            if len(user_message.strip()) > 40:
                fallback += "..."
            return fallback or "New chat"
        return title[:255]
