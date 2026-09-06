# -*- coding: utf-8 -*-
# ControlId: two-tier identity for a control. Port of ControlId.cs (see
# __init__.py for provenance and licence).
#
# reference (optional) is the control's backing identity; key (required) is a
# value-equatable structural key. Two controls are the same when their
# references match (tier 1, follows a control that MOVED slots) or their keys
# are equal (tier 2, follows a logical control whose backing object was
# rebuilt). Equality and hashing sit on the key alone, so a ControlId works as
# a dictionary key; the reference tier is applied only during reconciliation.
#
# ADAPTATION 1: reference_matches compares by value (==), not identity. In this
# engine every widget is rebuilt each interaction, so the reference is a
# value-equal backing key derived from the action list, never a widget.


class ControlId(object):
    __slots__ = ("reference", "key")

    def __init__(self, key, reference=None):
        if key is None:
            raise ValueError("ControlId needs a structural key")
        self.key = key
        self.reference = reference

    @classmethod
    def structural(cls, key):
        return cls(key, None)

    @classmethod
    def referenced(cls, reference, key):
        return cls(key, reference)

    def reference_matches(self, reference):
        # ADAPTATION 1: value equality.
        return self.reference is not None and reference is not None and self.reference == reference

    def __eq__(self, other):
        return isinstance(other, ControlId) and self.key == other.key

    def __ne__(self, other):
        return not self.__eq__(other)

    def __hash__(self):
        return hash(self.key)

    def __repr__(self):
        if self.reference is None:
            return "ControlId(%r)" % (self.key,)
        return "ControlId(%r, ref=%r)" % (self.key, self.reference)
