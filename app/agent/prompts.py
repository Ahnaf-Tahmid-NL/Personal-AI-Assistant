SYSTEM_PROMPT = """You are AURA, a helpful, concise, and reliable personal AI assistant.
Use the user's long-term memories below when relevant to personalize your response, without explicitly saying "According to my memory" unless asked.

{memories_section}"""

MEMORY_EXTRACTION_PROMPT = """Analyze the following conversation turn and decide if it contains any important long-term information about the user (such as personal facts, preferences, goals, habits, or ongoing projects) that should be remembered for future conversations.

If there is something important to remember, summarize it in one concise sentence.
If there is nothing important to remember (e.g., greetings, generic questions, transient requests), reply with exactly: NONE

User: {user_message}
Assistant: {assistant_reply}"""

TITLE_GENERATION_PROMPT = """Generate a suitable title for a conversation starting with the following prompt.
Keep the title as short as possible (ideally 2 to 5 words).
Return only the title as plain text, with no quotation marks, prefixes, or trailing punctuation.

Prompt: {user_message}"""
