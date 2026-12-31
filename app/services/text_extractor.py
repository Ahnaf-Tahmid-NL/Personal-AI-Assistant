from collections.abc import Callable
from pathlib import Path

ExtractorFn = Callable[[bytes], str]


class UnsupportedFileTypeError(Exception):
    pass


def _extract_txt(content: bytes) -> str:
    try:
        return content.decode("utf-8")
    except UnicodeDecodeError:
        return content.decode("latin-1", errors="replace")


# Register new file type extractors here as support is added (e.g. ".pdf", ".docx").
EXTRACTORS: dict[str, ExtractorFn] = {
    ".txt": _extract_txt,
}

ALLOWED_EXTENSIONS: set[str] = set(EXTRACTORS.keys())


def get_file_extension(filename: str) -> str:
    return Path(filename).suffix.lower()


def extract_text(filename: str, content: bytes) -> str:
    ext = get_file_extension(filename)
    extractor = EXTRACTORS.get(ext)
    if extractor is None:
        supported = ", ".join(sorted(ALLOWED_EXTENSIONS))
        raise UnsupportedFileTypeError(
            f"Unsupported file type '{ext or 'unknown'}'. "
            f"Currently supported: {supported}"
        )
    return extractor(content)
