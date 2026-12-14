# -*- coding: utf-8 -*-

import hashlib
import json
import re


def subscription_revision(row):
    """Bind stale forms and pending scheduler work to the exact shared rules."""
    fields = {field.name: getattr(row, field.name) for field in row.__table__.columns
              if field.name not in ("LACK", "IMAGE", "NOTE")}
    return hashlib.sha256(json.dumps(fields, sort_keys=True).encode()).hexdigest()


def normalize_filter_values(value):
    """
    Normalize subscription filter values from old single strings, JSON arrays,
    or current UI arrays into a clean list of strings.
    """
    if value is None:
        return []
    if isinstance(value, (list, tuple, set)):
        values = []
        for item in value:
            values.extend(normalize_filter_values(item))
        return _unique(values)
    if not isinstance(value, str):
        value = str(value)

    text = value.strip()
    if not text:
        return []
    if text.startswith("["):
        try:
            parsed = json.loads(text)
        except (TypeError, ValueError):
            parsed = None
        if isinstance(parsed, list):
            return normalize_filter_values(parsed)
    if "," in text:
        return _unique(part.strip() for part in text.split(",") if part.strip())
    return [text]


def serialize_filter_values(value):
    values = normalize_filter_values(value)
    if not values:
        return None
    return json.dumps(values, ensure_ascii=False)


def filter_values_label(value):
    return ", ".join(normalize_filter_values(value))


def matches_filter_values(text, value, patterns):
    values = normalize_filter_values(value)
    if not values:
        return True
    if not text:
        return False

    known_patterns = [
        patterns.get(item)
        for item in values
        if patterns.get(item)
    ]
    if not known_patterns:
        return True
    return any(re.search(pattern, text, re.IGNORECASE) for pattern in known_patterns)


def _unique(values):
    ret = []
    for value in values:
        if value and value not in ret:
            ret.append(value)
    return ret

