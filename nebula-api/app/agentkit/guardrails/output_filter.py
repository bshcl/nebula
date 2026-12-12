"""Output guardrails for player-facing NPC replies."""

from __future__ import annotations

import re
from collections.abc import Collection
from dataclasses import dataclass, field

ALLOWED_ANIM_ACTIONS = frozenset({"WAVE", "ANGRY", "THINK"})
OFFLINE_TAG = "[[SYSTEM:OFFLINE]]"

# [[ANIM:WAVE]] / [[GIFT:navigator_emblem]] / [[MOOD:72]] / [[SYSTEM:OFFLINE]]
_TAG_RE = re.compile(r"\[\[([A-Z]+):([^\]]+)\]\]")
_TOOL_XML_RE = re.compile(
    r"<\s*(tool_call|function|function_call|invoke)\b[^>]*>.*?</\s*\1\s*>",
    re.IGNORECASE | re.DOTALL,
)
_GIFT_ID_RE = re.compile(r"^[a-z0-9_]+$", re.IGNORECASE)
# A count tied to a bag word. Ordinary numbers ("waiting 3 days") do not match.
_INVENTORY_CLAIM_RE = re.compile(
    r"(?:"
    r"\byou have\s+\d+\b[^.!?\n]{0,60}\b(?:bag|inventory|backpack)\b"
    r"|"
    r"\b(?:bag|inventory|backpack)\b[^.!?\n]{0,40}\bhas\s+\d+\b"
    r")",
    re.IGNORECASE,
)


@dataclass
class GuardrailResult:
    text: str
    violations: list[str] = field(default_factory=list)

    @property
    def changed(self) -> bool:
        return bool(self.violations)


# An open "[[" longer than this is not one of our tags. Release it instead of
# holding the rest of the reply.
_MAX_OPEN_TAG = 80


def _resolve_tag(
    kind: str,
    value: str,
    *,
    allowed: set[str] | None,
    allow_offline: bool,
) -> tuple[str, str | None]:
    """Return the tag to keep, and a violation name when the model tag is dropped."""
    if kind == "ANIM":
        action = value.upper()
        if action in ALLOWED_ANIM_ACTIONS:
            return f"[[ANIM:{action}]]", None
        return "", f"removed_anim:{action}"

    if kind == "GIFT":
        item_id = value.strip()
        if not _GIFT_ID_RE.fullmatch(item_id):
            return "", f"removed_gift:{item_id}"
        if allowed is not None and item_id not in allowed:
            return "", f"removed_unknown_gift:{item_id}"
        return f"[[GIFT:{item_id}]]", None

    if kind == "MOOD":
        return "", "removed_model_mood_tag"

    if kind == "SYSTEM":
        if value.upper() == "OFFLINE":
            if allow_offline:
                return "", None
            return "", "removed_offline_tag"
        return "", f"removed_system:{value}"

    return "", f"removed_unknown_tag:{kind}"


class ReplyStreamFilter:
    """Yield player-visible text as tokens arrive.

    A ``[[...]]`` tag is held until it closes. Legal animation and gift tags are
    then forwarded in the same shape Unity already parses. Illegal tags and an
    unclosed ``[[`` are not forwarded. ``[[SYSTEM:OFFLINE]]`` and ``[[MOOD:]]``
    are always held back here; the chat route appends the real ones after the
    turn.
    """

    def __init__(self, *, allowed_gift_ids: Collection[str] | None = None) -> None:
        self._allowed = set(allowed_gift_ids) if allowed_gift_ids is not None else None
        self._pending = ""
        self.violations: list[str] = []

    def feed(self, token: str) -> str:
        self._pending += token
        emit: list[str] = []
        while True:
            start = self._pending.find("[[")
            if start == -1:
                emit.append(self._pending)
                self._pending = ""
                break
            emit.append(self._pending[:start])
            self._pending = self._pending[start:]
            end = self._pending.find("]]")
            if end == -1:
                if "\n" in self._pending or len(self._pending) > _MAX_OPEN_TAG:
                    emit.append("[[")
                    self._pending = self._pending[2:]
                    continue
                break
            raw = self._pending[: end + 2]
            self._pending = self._pending[end + 2 :]
            emit.append(self._accept(raw))
        return "".join(emit)

    def finish(self) -> str:
        pending = self._pending
        self._pending = ""
        if pending.startswith("[["):
            self._add("removed_partial_tag")
            return ""
        return pending

    def _accept(self, raw: str) -> str:
        match = _TAG_RE.fullmatch(raw)
        if match is None:
            self._add("removed_malformed_tag")
            return ""
        replacement, violation = _resolve_tag(
            match.group(1).upper(),
            match.group(2).strip(),
            allowed=self._allowed,
            allow_offline=False,
        )
        if violation:
            self._add(violation)
        return replacement

    def _add(self, violation: str) -> None:
        if violation not in self.violations:
            self.violations.append(violation)


# Older name. The stream filter now covers every in-band tag, including offline.
OfflineTagFilter = ReplyStreamFilter


def sanitize_npc_reply(
    text: str,
    *,
    allowed_gift_ids: Collection[str] | None = None,
    allow_offline: bool = False,
) -> GuardrailResult:
    """Clean one assistant reply before it is persisted / trusted.

    ``allowed_gift_ids`` is the catalog. When it is set, a well-formed
    ``[[GIFT:]]`` whose id is missing from that set is removed. When it is
    omitted, only the id shape is checked.

    ``allow_offline`` is true only when this turn's soul node used local Ollama.
    The offline marker is then appended once. A model-written copy is removed
    on every other turn.
    """
    if not text:
        return GuardrailResult(text="")

    allowed = set(allowed_gift_ids) if allowed_gift_ids is not None else None
    violations: list[str] = []
    cleaned = text

    without_xml, xml_count = _TOOL_XML_RE.subn("", cleaned)
    if xml_count:
        violations.append("stripped_tool_xml")
        cleaned = without_xml

    def _replace_tag(match: re.Match[str]) -> str:
        replacement, violation = _resolve_tag(
            match.group(1).upper(),
            match.group(2).strip(),
            allowed=allowed,
            allow_offline=allow_offline,
        )
        if violation:
            violations.append(violation)
        return replacement

    cleaned = _TAG_RE.sub(_replace_tag, cleaned)

    without_claims, claim_count = _INVENTORY_CLAIM_RE.subn("", cleaned)
    if claim_count:
        violations.append("removed_inventory_claim")
        cleaned = without_claims

    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    if allow_offline:
        cleaned = f"{cleaned} {OFFLINE_TAG}".strip() if cleaned else OFFLINE_TAG

    # De-dupe while preserving order
    unique: list[str] = []
    for item in violations:
        if item not in unique:
            unique.append(item)
    return GuardrailResult(text=cleaned, violations=unique)
