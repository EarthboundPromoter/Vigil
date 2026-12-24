# -*- coding: utf-8 -*-
"""Number the first ten available dialogue buttons on each NVL walk."""

from vigil import config


def digit_for(position):
    if 1 <= position <= 10:
        return str(position % 10)
    return None


def available(button):
    return (not button.locked and button.clicked is not None and button.is_sensitive())


def decorate(caption, digit):
    # Text widgets can survive restarts. Remove only our own separate
    # prefix, preserving inline displayables and the original substitutions.
    if config.get(u"choice_numbers") is not True or caption.locked:
        return
    old = getattr(caption, "_vigil_prefix", None)
    parts = caption.text
    if old and parts[:1] == [old]:
        parts = parts[1:]
    prefix = u"%s. " % digit if digit else None
    updated = [prefix] + parts if prefix else parts
    if updated != caption.text:
        # set_text normally replaces the source used for scope changes.
        source, scoped = caption.text_parameter, caption._uses_scope
        caption.set_text(updated, substitute=False)
        caption.text_parameter, caption._uses_scope = source, scoped
    caption._vigil_prefix = prefix
