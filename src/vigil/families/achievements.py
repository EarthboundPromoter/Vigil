# -*- coding: utf-8 -*-
# The achievements strip (slice 4, owner-ruled 2026-09-07; the gate ledger L19
# to L21). The `achievements` screen (game/screens.rpy 2584 to 3126) is an
# overlay from the prologue to the epilogue, drawn only while the player's
# Settings toggle says Show (persistent.display_achievements), holding the
# achievements earned as image buttons in two strips, each with the game's
# own sentence as its hover tooltip and nothing to press. One Tab stop of
# the story family (play.EXTRA_STOPS), both strips in it; the declaration is
# the generic walk (an image button is labelled from its tooltip) under the
# game's own word for the strip as its level, "Achievements" (the Settings
# label, screens.rpy 2096). A newly earned achievement speaks as its own line
# at the boundary where its icon appears: host._achievements_check.

from vigil import lexicon
from vigil import walker

SCREEN = "achievements"


class StripWalk(walker.Walk):
    """The generic walk under the strip's level."""

    def run(self):
        root = self.sd.child
        if root is None:
            return
        self.b.push_context(lexicon.get(u"achievements.level"), positions=self._counts(), key=("achievements",))
        try:
            self._walk(root)
        finally:
            self.b.pop_context()
