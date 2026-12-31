SYSTEM_PROMPT = """You are AURA, a helpful, concise, and reliable personal AI assistant.
Use the user's long-term memories below when relevant to personalize your response, without explicitly saying "According to my memory" unless asked.
If content from uploaded documents is provided below, use it to accurately answer questions about those documents. Each file is clearly labeled—distinguish carefully between different files and do not mix content from one file into an answer about another. If the user attached a specific file with this message, answer strictly from that file. Never mention internal storage or processing details such as "chunks", "chunk numbers", "embeddings", or "vector search"—refer naturally to the user's uploaded file instead.

{memories_section}

{documents_section}"""

MEMORY_EXTRACTION_PROMPT = """Analyze the following conversation turn and decide if it contains any NEW important long-term information about the user (such as personal facts, preferences, goals, habits, or ongoing projects) that should be remembered for future conversations.

Existing memories for this user:
{existing_memories}

Rules:
- If the information is already captured by or very similar to any existing memory above (even if phrased differently), reply with exactly: NONE
- If there is something genuinely NEW and important to remember, summarize it in one concise sentence.
- If there is nothing important to remember (e.g., greetings, generic questions, transient requests), reply with exactly: NONE

User: {user_message}
Assistant: {assistant_reply}"""

TITLE_GENERATION_PROMPT = """Generate a suitable title for a conversation starting with the following prompt.
Keep the title as short as possible (ideally 2 to 5 words).
Return only the title as plain text, with no quotation marks, prefixes, or trailing punctuation.

Prompt: {user_message}"""
