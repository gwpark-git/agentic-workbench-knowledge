"""Read source supplied by a cell command. Line ranges use zero-based editor indices."""
import io
import re
import tokenize

from .editing import InterfaceError, bounded, fields


_MARKER = re.compile(r"^#\s*request\s*:\s?(.*)$", re.I)
_BOILERPLATE = re.compile(r"^#\s*(?:!|[-*]?-?\s*coding[:=]|SPDX-|copyright\b|license\b)", re.I)
_RESERVED = re.compile(r"^#\s*(?:DOC\s*:|\[(?:SEC|DOC|PAGE|PLOT)\](?:\s|:|$)|wb-reference:v1 (?:begin|end)$|wb \| )",re.I)
_HEREDOC = re.compile(r"""(?<!<)<<(-?)[ \t]*(['"]?)([A-Za-z_][A-Za-z0-9_]*)\2""")


def python_comments(source):
    try:
        comments = {}
        for token in tokenize.generate_tokens(io.StringIO(source).readline):
            row, col = token.start
            if token.type == tokenize.COMMENT and not token.line[:col].strip():
                comments[row - 1] = (token.line[:col], token.string)
        return comments
    except (tokenize.TokenError, IndentationError, SyntaxError):
        raise InterfaceError("The Python source is incomplete. Finish the quoted text or type an instruction.") from None


def bash_comments(lines):
    comments = {}
    quote = None
    heredocs = []
    continued = False
    for row, line in enumerate(lines):
        if heredocs:
            name, strip_tabs = heredocs[0]
            if (line.lstrip("\t") if strip_tabs else line) == name:
                heredocs.pop(0)
            continue
        stripped = line.lstrip()
        if not quote and not continued and stripped.startswith("#"):
            comments[row] = (line[:len(line) - len(stripped)], stripped)
            continue
        i = 0
        continued = False
        while i < len(line):
            ch = line[i]
            if ch == "\\" and quote != "'":
                continued = i + 1 == len(line)
                i += 2
                continue
            if quote:
                if ch == quote:
                    quote = None
            elif ch in "'\"`":
                quote = ch
            elif ch == "#" and (i == 0 or line[i - 1].isspace()):
                break
            elif ch == "<" and line[i:i + 2] == "<<":
                if line[i:i + 3] == "<<<":
                    i += 3
                    continue
                match = _HEREDOC.match(line, i)
                if not match:
                    raise InterfaceError("Type an instruction for this shell delimiter.")
                heredocs.append((match[3], bool(match[1])))
                i = match.end()
                continue
            i += 1
    if quote or heredocs:
        raise InterfaceError("Complete the shell quote or here-document before using cell comments.")
    return comments


def markdown_blocks(lines):
    blocks = []
    fence = None
    start = None
    contents = []
    for row, line in enumerate(lines):
        stripped = line.lstrip(" ")
        if fence:
            if re.fullmatch(re.escape(fence[0]) + "{" + str(len(fence)) + ",}", stripped.rstrip()) and len(line) - len(stripped) <= 3:
                fence = None
            continue
        if start is None:
            if len(line) - len(stripped) > 3 or line.startswith("\t"):
                continue
            opener = re.match(r"(`{3,}|~{3,})", stripped)
            if opener:
                fence = opener[1]
                continue
            marker = re.match(r"<!--\s*#\s*request\s*:\s?(.*)", stripped, re.I)
            if not marker:
                continue
            start, contents, stripped = row, [], marker[1]
        text, closing, tail = stripped.partition("-->")
        contents.append(text)
        if closing:
            if tail.strip():
                raise InterfaceError("Place the Markdown request comment on its own lines.")
            blocks.append({"start": start, "end": row, "instruction": "\n".join(contents).strip()})
            start = None
    if start is not None:
        raise InterfaceError("Close the Markdown request with -->.")
    return blocks


def instructions(body, source_limit=16384):
    fields(body, ["cell_type", "source", "language"])
    source = bounded(body["source"], source_limit, blank=True)
    language = bounded(body["language"], 64, blank=True).lower()
    try:
        from wb_scientific_publishing.notebook.conventions import read_cues
    except ImportError:
        pass
    else:
        source, _ = read_cues(body["cell_type"], source, language)
    lines = source.splitlines()
    if body["cell_type"] == "markdown":
        lines = ["" if re.match(r"^\s*(?:(?:<!--\s*)?(?:#\s*DOC\s*:|(?:#\s*)?\[(?:SEC|DOC|PAGE|PLOT)\](?:\s|:|$))|<!-- wb-reference:v1 (?:begin|end) -->|> wb \| )",s,re.I) else s for s in lines]
        return {"blocks": markdown_blocks(lines), "ordinary": (
            "Develop the selected Markdown notes using their stated goals and notation."
            if any(s.strip() for s in lines) else "")}
    if body["cell_type"] != "code":
        raise InterfaceError("Choose a Code or Markdown cell.")
    header = lines[0].strip().split() if lines else []
    if header and header[0].startswith("%%"):
        language = header[0][2:].lower()
    if language in {"bash", "sh", "shell", "zsh"}:
        comments = bash_comments(lines)
    elif language in {"", "python", "python3"}:
        comments = python_comments(source)
    else:
        return {"blocks": [], "ordinary": ""}
    blocks = []
    ordinary = []
    skip = -1
    for row, (indent, comment) in comments.items():
        if row <= skip or _RESERVED.match(comment):
            continue
        marker = _MARKER.fullmatch(comment)
        if marker:
            parts, end = [marker[1]], row
            while end + 1 in comments:
                prefix, continuation = comments[end + 1]
                if prefix != indent or _MARKER.fullmatch(continuation) or _RESERVED.match(continuation):
                    break
                parts.append(continuation[1:].removeprefix(" "))
                end += 1
            blocks.append({"start": row, "end": end, "instruction": "\n".join(parts).strip()})
            skip = end
        elif not _BOILERPLATE.match(comment):
            ordinary.append(comment[1:].strip())
    instruction = "\n".join(ordinary).strip()
    if not instruction and re.search(r"\b(?:plt|ax|axes)\.(?:plot|scatter|hist|step|bar|subplots)\s*\(", "\n".join(s for i,s in enumerate(lines) if i not in comments)):
        instruction = "Apply my established plotting style and preserve the quantities and color assignments."
    return {"blocks": blocks, "ordinary": instruction}
