#!/usr/bin/env python3
"""Executable checks for the exact C state-machine transition table.

These tests do not claim to execute the C implementation on the host. The target
Unity suite exercises the C metadata and dispatch rules on the actual firmware.
"""

from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[2]
TABLE = ROOT / "components" / "mp_controller" / "state_machine_table.inc"
SOURCE = ROOT / "components" / "mp_controller" / "mp_state_machine.c"


def load_rules():
    text = TABLE.read_text(encoding="ascii")
    transitions = {}
    for match in re.finditer(r"MP_TRANSITION\((\w+),\s*(\w+),\s*(\w+)\)", text):
        source, event, destination = match.groups()
        key = (source, event)
        if key in transitions:
            raise AssertionError(f"duplicate transition: {key}")
        transitions[key] = destination
    actions = set(re.findall(r"MP_ACTION_STATE\((\w+)\)", text))
    failures = set(re.findall(r"MP_FAILURE_STATE\((\w+)\)", text))
    return transitions, actions, failures


TRANSITIONS, ACTION_STATES, FAILURE_STATES = load_rules()


def step(state, event):
    if event == "MP_FLOW_EVENT_ACTION_FAILED" and state in FAILURE_STATES:
        return "MP_FLOW_FEEDBACK"
    return TRANSITIONS.get((state, event), state)


class StateMachineTableTest(unittest.TestCase):
    def test_expected_wake_path(self):
        state = "MP_FLOW_IDLE"
        expected = [
            ("MP_FLOW_EVENT_WAKE", "MP_FLOW_LISTENING"),
            ("MP_FLOW_EVENT_COMMAND", "MP_FLOW_COMMAND"),
            ("MP_FLOW_EVENT_ACTION_DONE", "MP_FLOW_CAPTURE"),
            ("MP_FLOW_EVENT_ACTION_DONE", "MP_FLOW_RECORD"),
            ("MP_FLOW_EVENT_ACTION_DONE", "MP_FLOW_INFER"),
            ("MP_FLOW_EVENT_ACTION_DONE", "MP_FLOW_SAVE"),
            ("MP_FLOW_EVENT_ACTION_DONE", "MP_FLOW_FEEDBACK"),
            ("MP_FLOW_EVENT_FEEDBACK_DONE", "MP_FLOW_IDLE"),
        ]
        for event, destination in expected:
            with self.subTest(state=state, event=event):
                state = step(state, event)
                self.assertEqual(state, destination)
        self.assertEqual(state, "MP_FLOW_IDLE")

    def test_button_uses_same_action_chain(self):
        state = step("MP_FLOW_IDLE", "MP_FLOW_EVENT_BUTTON")
        self.assertEqual(state, "MP_FLOW_COMMAND")
        for destination in ("MP_FLOW_CAPTURE", "MP_FLOW_RECORD", "MP_FLOW_INFER",
                            "MP_FLOW_SAVE", "MP_FLOW_FEEDBACK", "MP_FLOW_IDLE"):
            event = ("MP_FLOW_EVENT_FEEDBACK_DONE" if state == "MP_FLOW_FEEDBACK"
                     else "MP_FLOW_EVENT_ACTION_DONE")
            state = step(state, event)
            self.assertEqual(state, destination)

    def test_listening_timeout_has_bounded_feedback(self):
        state = step("MP_FLOW_IDLE", "MP_FLOW_EVENT_WAKE")
        state = step(state, "MP_FLOW_EVENT_TIMEOUT")
        self.assertEqual(state, "MP_FLOW_FEEDBACK")
        self.assertEqual(step(state, "MP_FLOW_EVENT_FEEDBACK_DONE"), "MP_FLOW_IDLE")

    def test_cancel_skips_capture_and_returns_to_idle(self):
        state = step("MP_FLOW_IDLE", "MP_FLOW_EVENT_WAKE")
        state = step(state, "MP_FLOW_EVENT_CANCEL")
        self.assertEqual(state, "MP_FLOW_FEEDBACK")
        self.assertEqual(step(state, "MP_FLOW_EVENT_FEEDBACK_DONE"), "MP_FLOW_IDLE")

    def test_every_action_failure_recovers_to_idle(self):
        self.assertEqual(ACTION_STATES, FAILURE_STATES)
        self.assertEqual(ACTION_STATES, {
            "MP_FLOW_COMMAND", "MP_FLOW_CAPTURE", "MP_FLOW_RECORD",
            "MP_FLOW_INFER", "MP_FLOW_SAVE",
        })
        for action_state in ACTION_STATES:
            with self.subTest(action_state=action_state):
                feedback = step(action_state, "MP_FLOW_EVENT_ACTION_FAILED")
                self.assertEqual(feedback, "MP_FLOW_FEEDBACK")
                self.assertEqual(step(feedback, "MP_FLOW_EVENT_FEEDBACK_DONE"),
                                 "MP_FLOW_IDLE")

    def test_unrelated_events_do_not_change_state(self):
        invalid = [
            ("MP_FLOW_IDLE", "MP_FLOW_EVENT_ACTION_DONE"),
            ("MP_FLOW_LISTENING", "MP_FLOW_EVENT_ACTION_DONE"),
            ("MP_FLOW_CAPTURE", "MP_FLOW_EVENT_WAKE"),
            ("MP_FLOW_FEEDBACK", "MP_FLOW_EVENT_ACTION_FAILED"),
            ("MP_FLOW_IDLE", "MP_FLOW_EVENT_FEEDBACK_DONE"),
        ]
        for state, event in invalid:
            with self.subTest(state=state, event=event):
                self.assertEqual(step(state, event), state)

    def test_c_implementation_consumes_this_table(self):
        source = SOURCE.read_text(encoding="ascii")
        self.assertGreaterEqual(source.count('#include "state_machine_table.inc"'), 3)
        self.assertIn("MP_FLOW_IGNORED_STALE", source)
        self.assertIn("MP_FLOW_IGNORED_DUPLICATE", source)
        self.assertIn("event->command_id > 3", source)


if __name__ == "__main__":
    unittest.main(verbosity=2)
