# ganger-backend/modules/swift_check.py
"""
Real Swift syntax validation (no Xcode required) using tree-sitter-swift.

Used to:
  * decide honestly whether a converted file is 'Verified' or needs a warning,
  * give the AI translator a chance to repair its own syntax errors.

If tree-sitter-swift is not installed the checker reports `available=False`
and callers should treat the result as "unchecked" rather than "passed".
"""
import re

try:
    import tree_sitter
    import tree_sitter_swift

    _PARSER = tree_sitter.Parser(tree_sitter.Language(tree_sitter_swift.language()))
except Exception:  # package missing or incompatible version
    _PARSER = None


def is_available() -> bool:
    return _PARSER is not None


def _strip_preview_macros(code: str) -> str:
    """#Preview { ... } is valid Swift 5.9 but not understood by older grammars."""
    return re.sub(r"^#Preview\s*(?:\([^)]*\))?\s*\{.*?^\}", "", code, flags=re.S | re.M)


def check_swift_syntax(code: str, max_errors: int = 6) -> dict:
    """
    Returns:
        {"available": bool, "ok": bool | None, "errors": [{"line": int, "text": str}]}
    ok is None when the checker is unavailable.
    """
    if _PARSER is None:
        return {"available": False, "ok": None, "errors": []}

    source = _strip_preview_macros(code or "")
    data = source.encode("utf-8")
    tree = _PARSER.parse(data)
    if not tree.root_node.has_error:
        return {"available": True, "ok": True, "errors": []}

    lines = source.split("\n")
    errors, seen = [], set()

    def walk(node):
        if len(errors) >= max_errors:
            return
        if node.type == "ERROR" or node.is_missing:
            row = node.start_point[0]
            if row not in seen:
                seen.add(row)
                text = lines[row].strip() if row < len(lines) else ""
                label = "missing token" if node.is_missing else "unexpected syntax"
                errors.append({"line": row + 1, "text": f"{label}: {text[:120]}"})
            return  # don't descend into an error node
        for child in node.children:
            walk(child)

    walk(tree.root_node)
    return {"available": True, "ok": False, "errors": errors}
