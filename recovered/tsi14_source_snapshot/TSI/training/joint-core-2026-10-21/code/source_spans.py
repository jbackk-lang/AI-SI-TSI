"""Structural source declarations, including declarations inside user turns."""
import re
SOURCE_PATTERN=re.compile(r'(?im)^(?![ \t]*>)(?:[^\r\n]*?(?:źródło|source)[ \t]*|[ \t]*)\[S(\d+)\][ \t]*:?[ \t]*([^\r\n]+)')
