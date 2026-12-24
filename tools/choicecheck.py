# -*- coding: utf-8 -*-
"""Run with the game's python -B tools/choicecheck.py outside the game."""
import os
import sys
import types

# The game interpreter may strip assert statements.
def check(condition):
    if not condition:
        raise AssertionError("check failed")


sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from vigil import choices, config, host, keys, service


class Caption(object):
    locked = False
    text = [u"1. Original", object()]
    text_parameter = [u"[name]"]
    _uses_scope = True

    def set_text(self, text, substitute):
        check(substitute is False)
        self.text = self.text_parameter = text
        self._uses_scope = False


class Button(object):
    locked = False
    enabled = True
    clicked = ["choice", "side effect"]
    activate_sound = None

    def is_sensitive(self):
        return self.enabled


config._loaded[0] = True
check([choices.digit_for(i) for i in range(1, 12)] == list("1234567890") + [None])
caption = Caption()
for n in ("1", "1", "0"):
    choices.decorate(caption, n)
    check(caption.text == [n + ". "] + Caption.text)
    check(caption._uses_scope and caption.text_parameter == Caption.text_parameter)
choices.decorate(caption, None)
check(caption.text == Caption.text)
config._values["choice_numbers"] = False
choices.decorate(caption, "1")
check(caption.text == Caption.text)

button = Button()
button.style = button
node = types.ModuleType("node")
node.widget, node.choice_digit = button, "0"
host._graph = object()
host._declared = host.families.Declared()
host._declared.nodes = [node]
press = keys.bindings()["noshift_K_0"]
keys.input_active = lambda: False
host._family = ("input", 1)
check(press() is None)
host._family = ("story", 2)
keys.input_active = lambda: True
check(press() is None)
keys.input_active = lambda: False
button.enabled = False
check(press() is None)
button.enabled = True
check(host.choice_button("1") is None)

renpy = sys.modules["renpy"] = types.ModuleType("renpy")
renpy.display = sys.modules["renpy.display"] = types.ModuleType("display")
renpy.display.behavior = sys.modules["renpy.display.behavior"] = types.ModuleType("behavior")
renpy.exports = sys.modules["renpy.exports"] = types.ModuleType("exports")
renpy.exports.play = lambda sound: None
service.player_acted = lambda: None
renpy.display.behavior.run = lambda actions: actions
check(press() is button.clicked)
host._declared.nodes = []
check(press() is None)
config._values["choice_shortcuts"] = False
check("noshift_K_0" not in keys.bindings())
check("K_RETURN" in keys.bindings())
print("choicecheck: passed")
