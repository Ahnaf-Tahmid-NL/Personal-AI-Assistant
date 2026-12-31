import re


def chunk_by_paragraph(text: str) -> list[str]:
    """Split text into non-empty chunks paragraph-wise."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    paragraphs = re.split(r"\n\s*\n+", normalized)
    return [p.strip() for p in paragraphs if p.strip()]
