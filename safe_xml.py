#!/usr/bin/env python3
"""
Hardened, zero-dependency pure-Python XML parser (ElementTree-compatible subset).

Security properties:
- Zero stdlib `xml.*` imports (immune to expat/DTD/billion-laughs vulnerabilities).
- Rejects ANY `<!` construct other than `<!-- ... -->` and `<![CDATA[ ... ]]>`.
- Enforces `max_bytes` (before decode), `max_depth`, `max_elements`, and `max_attributes`.
- Rejects UTF-16/UTF-32 BOMs, BOM/encoding mismatches, unknown named entities,
  and illegal XML 1.0 characters or numeric character references.
- Implements XML Namespaces 1.0 (default namespace on elements only, built-in
  `xml:` prefix, `xmlns`/`xmlns:*` excluded from `.attrib`).
"""
from __future__ import annotations

import re
from typing import Iterator

_XML_NAMESPACE = "http://www.w3.org/XML/1998/namespace"
_XMLNS_NAMESPACE = "http://www.w3.org/2000/xmlns/"

_PREDEFINED_ENTITIES = {
    "amp": "&",
    "lt": "<",
    "gt": ">",
    "quot": '"',
    "apos": "'",
}

# XML 1.0 5th Edition NameStartChar / NameChar (excluding surrogate/non-char ranges)
_NAME_START = (
    r"A-Za-z_:"
    r"\u00C0-\u00D6\u00D8-\u00F6\u00F8-\u02FF\u0370-\u037D\u037F-\u1FFF"
    r"\u200C-\u200D\u2070-\u218F\u2C00-\u2FEF\u3001-\uD7FF\uF900-\uFDCF"
    r"\uFDF0-\uFFFD\U00010000-\U000EFFFF"
)
_NAME_CHAR = _NAME_START + r"0-9.\u00B7\u0300-\u036F\u203F-\u2040-"
_NAME = f"[{_NAME_START}][{_NAME_CHAR}]*"

_ATTR_PAIR = r"""\s+""" + f"(?:{_NAME})" + r"""\s*=\s*(?:"[^"<]*"|'[^'<]*')"""
_TOKEN_RE = re.compile(
    rf"([^<]+)"
    rf"|<!--([\s\S]*?)-->"
    rf"|<!\[CDATA\[([\s\S]*?)\]\]>"
    rf"|<\?({_NAME})(?:\s[\s\S]*?)?\?>"
    rf"|</({_NAME})\s*>"
    rf"|<({_NAME})((?:{_ATTR_PAIR})*)\s*(/?)>",
    re.DOTALL,
)
_ATTR_RE = re.compile(rf"""\s+({_NAME})\s*=\s*(?:"([^"<]*)"|'([^'<]*)')""")
_ENTITY_RE = re.compile(r"&(#[0-9]+|#x[0-9a-fA-F]+|[A-Za-z_][A-Za-z0-9._:-]*);|&")
_ILLEGAL_XML_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")
_XML_DECL_ENCODING_RE = re.compile(r"""\bencoding\s*=\s*(?:"([^"]*)"|'([^']*)')""")
_XML_DECL_VALID_RE = re.compile(
    r"""^<\?xml\s+version\s*=\s*(?:"1\.[01]"|'1\.[01]')"""
    r"""(?:\s+encoding\s*=\s*(?:"[A-Za-z][A-Za-z0-9._-]*"|'[A-Za-z][A-Za-z0-9._-]*'))?"""
    r"""(?:\s+standalone\s*=\s*(?:"(?:yes|no)"|'(?:yes|no)'))?\s*\?>"""
)


class SafeXMLError(ValueError):
    """Raised when XML input violates syntax, namespace, resource-limit, or security rules."""


def _is_valid_xml_codepoint(cp: int) -> bool:
    return (
        cp == 0x9
        or cp == 0xA
        or cp == 0xD
        or (0x20 <= cp <= 0xD7FF)
        or (0xE000 <= cp <= 0xFFFD)
        or (0x10000 <= cp <= 0x10FFFF)
    )


def _replace_entity(match: re.Match[str]) -> str:
    ent = match.group(1)
    if ent is None:
        raise SafeXMLError("Bare '&' is not allowed in XML")
    if ent[0] == "#":
        if len(ent) > 1 and ent[1] in ("x", "X"):
            cp = int(ent[2:], 16)
        else:
            cp = int(ent[1:], 10)
        if not _is_valid_xml_codepoint(cp):
            raise SafeXMLError(f"Illegal XML 1.0 character reference: &#{ent[1:]};")
        return chr(cp)
    val = _PREDEFINED_ENTITIES.get(ent)
    if val is None:
        raise SafeXMLError(f"Unsupported or unknown XML entity: &{ent};")
    return val


def _unescape_xml_text(text: str) -> str:
    if "&" not in text:
        return text
    return _ENTITY_RE.sub(_replace_entity, text)


def _resolve_query_tag(part: str, namespaces: dict[str, str] | None) -> str:
    if part.startswith("{"):
        return part
    if ":" in part:
        prefix, local = part.split(":", 1)
        if not namespaces or prefix not in namespaces:
            raise SafeXMLError(f"Namespace prefix {prefix!r} not found in namespaces map")
        uri = namespaces[prefix]
        return f"{{{uri}}}{local}" if uri else local
    return part


def _split_xpath(path: str) -> list[str]:
    if "{" not in path:
        return path.split("/")
    parts: list[str] = []
    cur: list[str] = []
    in_brace = False
    for ch in path:
        if ch == "{":
            in_brace = True
            cur.append(ch)
        elif ch == "}":
            in_brace = False
            cur.append(ch)
        elif ch == "/" and not in_brace:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    if in_brace:
        raise SafeXMLError(f"Unclosed '{{' in path: {path!r}")
    parts.append("".join(cur))
    return parts


class SafeXMLElement:
    """Minimal, memory-compact ElementTree-compatible element."""

    __slots__ = ("tag", "attrib", "text", "_children")

    def __init__(
        self,
        tag: str,
        attrib: dict[str, str] | None = None,
        text: str | None = None,
    ) -> None:
        self.tag: str = tag
        self.attrib: dict[str, str] = attrib if attrib is not None else {}
        self.text: str | None = text
        self._children: list[SafeXMLElement] = []

    def __iter__(self) -> Iterator[SafeXMLElement]:
        return iter(self._children)

    def __len__(self) -> int:
        return len(self._children)

    def __getitem__(self, idx: int) -> SafeXMLElement:
        return self._children[idx]

    def iter(self, tag: str | None = None) -> Iterator[SafeXMLElement]:
        want_all = tag is None or tag == "*"
        stack = [self]
        while stack:
            node = stack.pop()
            if want_all or node.tag == tag:
                yield node
            children = node._children
            if children:
                stack.extend(reversed(children))

    def find(self, path: str, namespaces: dict[str, str] | None = None) -> SafeXMLElement | None:
        if "/" not in path and path != "." and path != "*":
            target = _resolve_query_tag(path, namespaces)
            for child in self._children:
                if child.tag == target:
                    return child
            return None
        matches = self.findall(path, namespaces)
        return matches[0] if matches else None

    def findall(self, path: str, namespaces: dict[str, str] | None = None) -> list[SafeXMLElement]:
        if not path:
            raise SafeXMLError("Empty findall path")
        if "/" not in path and path != "." and path != "*":
            target = _resolve_query_tag(path, namespaces)
            return [child for child in self._children if child.tag == target]
        if path == ".":
            return [self]

        parts = _split_xpath(path)
        if len(parts) == 1 and parts[0] not in (".", "*", ""):
            target = _resolve_query_tag(parts[0], namespaces)
            return [child for child in self._children if child.tag == target]
        nodes: list[SafeXMLElement] = [self]
        descendant = False
        for idx, part in enumerate(parts):
            if part == ".":
                if idx == 0:
                    continue
                continue
            if part == "":
                if idx == 0:
                    raise SafeXMLError(f"Absolute paths are not supported: {path!r}")
                descendant = True
                continue
            want_all = part == "*"
            target = "" if want_all else _resolve_query_tag(part, namespaces)
            next_nodes: list[SafeXMLElement] = []
            if descendant:
                descendant = False
                seen_ids: set[int] = set()
                for n in nodes:
                    for c in n._children:
                        for d in c.iter():
                            did = id(d)
                            if did not in seen_ids and (want_all or d.tag == target):
                                seen_ids.add(did)
                                next_nodes.append(d)
            else:
                for n in nodes:
                    for c in n._children:
                        if want_all or c.tag == target:
                            next_nodes.append(c)
            nodes = next_nodes
        if descendant:
            raise SafeXMLError(f"Trailing '//' in path: {path!r}")
        return nodes


def _decode_xml_input(data: bytes | str, max_bytes: int) -> str:
    if isinstance(data, (bytes, bytearray)):
        raw = bytes(data) if isinstance(data, bytearray) else data
        if len(raw) > max_bytes:
            raise SafeXMLError(f"XML payload exceeds max_bytes ({len(raw)} > {max_bytes})")

        if raw.startswith((b"\xff\xfe\x00\x00", b"\x00\x00\xfe\xff")):
            raise SafeXMLError("UTF-32 BOM is not supported")
        if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
            raise SafeXMLError("UTF-16 BOM is not supported")

        has_utf8_bom = raw.startswith(b"\xef\xbb\xbf")
        payload = raw[3:] if has_utf8_bom else raw

        codec = "utf-8"
        if payload.startswith(b"<?xml") and len(payload) > 5 and payload[5:6] in (b" ", b"\t", b"\r", b"\n"):
            end_decl = payload.find(b"?>", 0, 512)
            if end_decl == -1:
                raise SafeXMLError("Malformed XML declaration")
            try:
                decl_str = payload[: end_decl + 2].decode("ascii")
            except UnicodeDecodeError as exc:
                raise SafeXMLError("Non-ASCII character in XML declaration") from exc
            if "\r" in decl_str:
                decl_str = decl_str.replace("\r\n", "\n").replace("\r", "\n")
            if not _XML_DECL_VALID_RE.match(decl_str):
                raise SafeXMLError("Malformed XML declaration")
            m_enc = _XML_DECL_ENCODING_RE.search(decl_str)
            if m_enc:
                declared = (m_enc.group(1) or m_enc.group(2) or "").strip().lower()
                if declared in ("utf-8", "utf8"):
                    codec = "utf-8"
                elif declared in ("ascii", "us-ascii"):
                    if has_utf8_bom:
                        raise SafeXMLError("UTF-8 BOM conflicts with ASCII encoding declaration")
                    codec = "ascii"
                elif declared in ("iso-8859-1", "latin-1", "latin1"):
                    if has_utf8_bom:
                        raise SafeXMLError("UTF-8 BOM conflicts with ISO-8859-1 encoding declaration")
                    codec = "latin-1"
                else:
                    raise SafeXMLError(f"Unsupported XML encoding declaration: {declared!r}")

        try:
            return payload.decode(codec)
        except UnicodeDecodeError as exc:
            raise SafeXMLError(f"Failed to decode XML as {codec}: {exc}") from exc

    if isinstance(data, str):
        byte_len = len(data.encode("utf-8", errors="surrogatepass"))
        if byte_len > max_bytes:
            raise SafeXMLError(f"XML string exceeds max_bytes ({byte_len} > {max_bytes})")
        has_bom = data.startswith("\ufeff")
        text = data[1:] if has_bom else data
        if text.startswith("<?xml") and len(text) > 5 and text[5] in (" ", "\t", "\r", "\n"):
            end_decl = text.find("?>", 0, 512)
            if end_decl == -1:
                raise SafeXMLError("Malformed XML declaration")
            decl_str = text[: end_decl + 2]
            if "\r" in decl_str:
                decl_str = decl_str.replace("\r\n", "\n").replace("\r", "\n")
            if not _XML_DECL_VALID_RE.match(decl_str):
                raise SafeXMLError("Malformed XML declaration")
            m_enc = _XML_DECL_ENCODING_RE.search(decl_str)
            if m_enc:
                declared = (m_enc.group(1) or m_enc.group(2) or "").strip().lower()
                if declared not in ("utf-8", "utf8", "ascii", "us-ascii", "iso-8859-1", "latin-1", "latin1"):
                    raise SafeXMLError(f"Unsupported XML encoding declaration: {declared!r}")
                if has_bom and declared not in ("utf-8", "utf8"):
                    raise SafeXMLError(f"UTF-8 BOM conflicts with {declared!r} encoding declaration")
        return text

    raise SafeXMLError(f"Expected bytes or str XML input, got {type(data).__name__}")


def _resolve_tag_name(raw_tag: str, ns_map: dict[str, str]) -> str:
    if ":" in raw_tag:
        prefix, local = raw_tag.split(":", 1)
        if not local or ":" in local:
            raise SafeXMLError(f"Invalid qualified tag name: {raw_tag!r}")
        uri = ns_map.get(prefix)
        if not uri:
            raise SafeXMLError(f"Undeclared namespace prefix: {prefix!r}")
        return f"{{{uri}}}{local}"
    default_uri = ns_map.get("")
    return f"{{{default_uri}}}{raw_tag}" if default_uri else raw_tag


def safe_xml_fromstring(
    data: bytes | str,
    *,
    max_bytes: int = 32 * 1024 * 1024,
    max_depth: int = 64,
    max_elements: int = 2_000_000,
    max_attributes: int = 128,
) -> SafeXMLElement:
    """Parse XML bytes/str safely into a SafeXMLElement tree."""
    if max_bytes <= 0 or max_depth <= 0 or max_elements <= 0 or max_attributes <= 0:
        raise SafeXMLError("max_bytes, max_depth, max_elements, and max_attributes must be positive")

    text = _decode_xml_input(data, max_bytes)
    if "\r" in text:
        text = text.replace("\r\n", "\n").replace("\r", "\n")
    if _ILLEGAL_XML_CHARS_RE.search(text):
        raise SafeXMLError("Illegal XML 1.0 character in document")

    base_ns: dict[str, str] = {"xml": _XML_NAMESPACE, "": ""}
    base_ns_id = 0
    next_ns_id = 1
    tag_cache: dict[tuple[int, str], str] = {}

    # Stack entries: (element, raw_tag, prev_text, prev_text_parts, prev_has_children, prev_ns_map, prev_ns_id)
    stack: list[tuple[SafeXMLElement, str, str | None, list[str] | None, bool, dict[str, str], int]] = []
    root: SafeXMLElement | None = None
    cur_ns = base_ns
    cur_ns_id = base_ns_id
    cur_text: str | None = None
    cur_text_parts: list[str] | None = None
    cur_has_children = False
    elem_count = 0

    pos = 0
    n = len(text)
    token_match = _TOKEN_RE.match
    attr_re_finditer = _ATTR_RE.finditer
    unescape = _unescape_xml_text

    while pos < n:
        m = token_match(text, pos)
        if m is None:
            snippet = text[pos : pos + 32]
            raise SafeXMLError(f"Invalid or forbidden XML syntax near {snippet!r}")
        pos = m.end()

        txt_tok = m.group(1)
        if txt_tok is not None:
            if not stack:
                if txt_tok.strip(" \t\n\r"):
                    raise SafeXMLError("Non-whitespace character data outside root element")
                continue
            if "]]>" in txt_tok:
                raise SafeXMLError("']]>' is not permitted in XML character data")
            if not cur_has_children:
                if "&" in txt_tok:
                    txt_tok = unescape(txt_tok)
                if cur_text_parts is not None:
                    cur_text_parts.append(txt_tok)
                elif cur_text is None:
                    cur_text = txt_tok
                else:
                    cur_text_parts = [cur_text, txt_tok]
                    cur_text = None
            continue

        start_tag = m.group(6)
        if start_tag is not None:
            if root is not None and not stack:
                raise SafeXMLError("Multiple root elements are not permitted")
            elem_count += 1
            if elem_count > max_elements:
                raise SafeXMLError(f"XML element count exceeds max_elements ({max_elements})")
            if len(stack) + 1 > max_depth:
                raise SafeXMLError(f"XML nesting depth exceeds max_depth ({max_depth})")

            attr_str = m.group(7)
            self_close = bool(m.group(8))

            elem_ns = cur_ns
            elem_ns_id = cur_ns_id
            attrib: dict[str, str] = {}

            if attr_str:
                raw_attrs: list[tuple[str, str]] = []
                seen_raw_attrs: set[str] = set()
                has_xmlns = "xmlns" in attr_str
                if has_xmlns:
                    elem_ns = cur_ns.copy()
                    elem_ns_id = next_ns_id
                    next_ns_id += 1

                attr_count = 0
                for am in attr_re_finditer(attr_str):
                    attr_count += 1
                    if attr_count > max_attributes:
                        raise SafeXMLError(
                            f"XML element attribute count exceeds max_attributes ({max_attributes})"
                        )
                    aname = am.group(1)
                    if aname in seen_raw_attrs:
                        raise SafeXMLError(f"Duplicate attribute {aname!r}")
                    seen_raw_attrs.add(aname)
                    aval = am.group(2) if am.group(2) is not None else am.group(3)
                    if "\t" in aval or "\n" in aval:
                        aval = aval.replace("\t", " ").replace("\n", " ")
                    if "&" in aval:
                        aval = unescape(aval)

                    if has_xmlns and aname == "xmlns":
                        if aval == _XMLNS_NAMESPACE or aval == _XML_NAMESPACE:
                            raise SafeXMLError("Reserved namespace URI in default xmlns")
                        elem_ns[""] = aval
                    elif has_xmlns and aname.startswith("xmlns:"):
                        pfx = aname[6:]
                        if not pfx or ":" in pfx or pfx in ("xml", "xmlns"):
                            raise SafeXMLError(f"Invalid namespace prefix declaration: {aname!r}")
                        if not aval:
                            raise SafeXMLError(f"Empty namespace URI for prefix {pfx!r}")
                        if aval in (_XML_NAMESPACE, _XMLNS_NAMESPACE):
                            raise SafeXMLError(f"Reserved namespace URI for prefix {pfx!r}")
                        elem_ns[pfx] = aval
                    else:
                        raw_attrs.append((aname, aval))

                for aname, aval in raw_attrs:
                    if ":" in aname:
                        apfx, alocal = aname.split(":", 1)
                        if not alocal or ":" in alocal:
                            raise SafeXMLError(f"Invalid qualified attribute name: {aname!r}")
                        auri = elem_ns.get(apfx)
                        if not auri:
                            raise SafeXMLError(f"Undeclared namespace prefix in attribute: {apfx!r}")
                        resolved_aname = f"{{{auri}}}{alocal}"
                    else:
                        resolved_aname = aname
                    if resolved_aname in attrib:
                        raise SafeXMLError(f"Duplicate expanded attribute {resolved_aname!r}")
                    attrib[resolved_aname] = aval

            cache_key = (elem_ns_id, start_tag)
            resolved_tag = tag_cache.get(cache_key)
            if resolved_tag is None:
                resolved_tag = _resolve_tag_name(start_tag, elem_ns)
                tag_cache[cache_key] = resolved_tag

            el = SafeXMLElement(resolved_tag, attrib)
            if stack:
                stack[-1][0]._children.append(el)
                cur_has_children = True
            else:
                root = el

            if not self_close:
                stack.append((el, start_tag, cur_text, cur_text_parts, cur_has_children, cur_ns, cur_ns_id))
                cur_ns = elem_ns
                cur_ns_id = elem_ns_id
                cur_text = None
                cur_text_parts = None
                cur_has_children = False
            continue

        end_tag = m.group(5)
        if end_tag is not None:
            if not stack:
                raise SafeXMLError(f"Unexpected closing tag </{end_tag}>")
            el, open_raw, prev_text, prev_text_parts, prev_has_children, prev_ns, prev_ns_id = stack.pop()
            if open_raw != end_tag:
                raise SafeXMLError(f"Mismatched closing tag </{end_tag}> (expected </{open_raw}>)")
            if cur_text_parts is not None:
                el.text = "".join(cur_text_parts)
            elif cur_text is not None:
                el.text = cur_text
            cur_text = prev_text
            cur_text_parts = prev_text_parts
            cur_has_children = prev_has_children
            cur_ns = prev_ns
            cur_ns_id = prev_ns_id
            continue

        cdata_tok = m.group(3)
        if cdata_tok is not None:
            if not stack:
                raise SafeXMLError("CDATA section outside root element")
            if not cur_has_children and cdata_tok:
                if cur_text_parts is not None:
                    cur_text_parts.append(cdata_tok)
                elif cur_text is None:
                    cur_text = cdata_tok
                else:
                    cur_text_parts = [cur_text, cdata_tok]
                    cur_text = None
            continue

        comment_tok = m.group(2)
        if comment_tok is not None:
            if "--" in comment_tok:
                raise SafeXMLError("'--' is not permitted inside XML comments")
            continue

        pi_target = m.group(4)
        if pi_target is not None:
            if pi_target.lower() == "xml" and m.start() != 0:
                raise SafeXMLError("XML declaration is only allowed at the start of the document")
            continue

    if pos != n:
        snippet = text[pos : pos + 32]
        raise SafeXMLError(f"Invalid or unclosed XML syntax near {snippet!r}")
    if stack:
        raise SafeXMLError(f"Unclosed XML element <{stack[-1][1]}>")
    if root is None:
        raise SafeXMLError("Document contains no root XML element")
    return root
