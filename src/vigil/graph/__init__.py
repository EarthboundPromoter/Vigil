# -*- coding: utf-8 -*-
# The key-graph navigation core, a Python 2.7 port.
#
# ALTERED SOURCE VERSION. This package is a port to Python of the five
# game-agnostic C# files of the key-graph core in Bradley Renshaw's wotr-access
# (src/UI/Graph/: ControlId, GraphTypes, GraphBuilder, KeyGraph, GraphAnnouncer),
# itself in the lineage Factorio Access (key-graph.lua, menu.lua) -> Tanglebeep
# (two-tier identity, ported with permission) -> wotr-access (Tab-stops, regions,
# the parent stack, tree operations, announcement composition). The original is
# zlib-licensed, Copyright (c) 2026 Bradley Renshaw; the licence text travels
# with these sources as LICENSE in this folder, and this notice must not be
# removed. This is not the original software and must not be represented as it.
#
# What the port changes, marked ADAPTATION at each site:
#   1. Tier-1 identity compares a value-equal backing key rather than object
#      identity, because Ren'Py rebuilds every widget and action object each
#      interaction (renpy/display/screen.py 626 to 630); the backing key is the
#      value the action carries (a Jump label, a ChoiceReturn value, a
#      Preference tuple, a slot number). UI_GRAPH_APPLICABILITY.md, "The
#      structural keys".
#   2. The pull runs at interaction boundaries and on each mod operation, never
#      per frame (the charter's calibration); the host, not this package, owns
#      the clock.
#   3. The announcer returns structured parts, never a joined string (ruling
#      R10): Vigil's composer assembles every utterance under its own grammar.
#   4. Backing keys are never spoken (an invariant, confirmed 2026-09-05): no
#      code path in this package turns an identity into text.
#
# The core never speaks and never touches the engine: every operation returns
# a result the host announces, and the host mirrors the cursor into the
# engine's own focus slot.

from vigil.graph.controlid import ControlId
from vigil.graph.types import (UP, RIGHT, DOWN, LEFT, DIRS, KIND_LABEL, KIND_ROLE, KIND_VALUE,
                               KIND_SELECTED, KIND_ENABLED, KIND_TOOLTIP, KIND_POSITION,
                               Part, ControlType, Vtable, Transition, Node, Render, State)
from vigil.graph.builder import Builder
from vigil.graph.keygraph import KeyGraph, MoveResult, TreeResult
from vigil.graph import announcer
