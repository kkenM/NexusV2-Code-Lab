"""New teaching requirements, not original repository tests."""
import unittest
from adapter import build, audit_records
from northstar.auth import Actor
from northstar.errors import AuthorizationError, CustomerNotFoundError
from pathlib import Path
from tempfile import TemporaryDirectory
from northstar.audit import AuditLog

SECRET = "PRIVATE-REASON-42"
class Contract(unittest.TestCase):
    def setUp(self):
        # Isolate each test so records cannot leak between tests.
        self.temp_dir = TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

        audit_path = Path(self.temp_dir.name) / "aduit.jsonl"
        self.s = build(audit_path)

    def command(self, role="manager", reason=SECRET, customer_id="c1"):
        return self.s.lifecycle.deactivate(Actor("u-review", role), customer_id, reason)
    
    def test_01_reason_stays_out_of_public_event(self):
        self.command()
        self.assertEqual(len(self.s.bus.published), 1)
        event = self.s.bus.published[0]
        self.assertEqual(event.event_type, "customer.deactivated")
        self.assertEqual(event.customer_id, "c1")
        self.assertEqual(event.payload.get("email"), "case@example.com")
        self.assertNotIn(SECRET, repr(self.s.bus.published))
        self.assertNotIn("reason", event.payload)

    def test_02_customer_gets_generic_notification(self):
        self.command()
        self.assertEqual(self.s.client.sent_messages,
            [("case@example.com", "Your Atlas account has been deactivated.")])
        
    def test_03_reason_is_retained_in_internal_audit(self):
        self.command(reason="  " + SECRET + "  ")
        self.assertEqual(audit_records(self.s),
            [{"customer_id":"c1", "actor_id":"u-review", "reason":SECRET}])
        
    def test_04_success_preserves_customer_result(self):
        result = self.command(role="admin")
        self.assertEqual(result.customer_id, "c1")
        self.assertFalse(result.active)
        self.assertFalse(self.s.repository.get("c1").active)

    def test_05_denied_command_has_no_effects(self):
        with self.assertRaises(AuthorizationError): self.command(role="viewer")
        self.assert_no_effects()

    def test_06_short_reason_has_no_effects(self):
        with self.assertRaises(ValueError): self.command(reason="  no  ")
        self.assert_no_effects()

    def test_07_missing_customer_has_no_effects(self):
        with self.assertRaises(CustomerNotFoundError): self.command(customer_id="missing")
        self.assert_no_effects()

    def assert_no_effects(self):
        self.assertTrue(self.s.repository.get("c1").active)
        self.assertEqual(self.s.bus.published, [])
        self.assertEqual(self.s.client.sent_messages, [])
        self.assertEqual(audit_records(self.s), [])

    def test_08_notification_failure_does_not_erase_audit(self):
        def fail(*args): raise RuntimeError("simulated notification failure")
        self.s.client.send = fail
        with self.assertRaises(RuntimeError): self.command()
        self.assertFalse(self.s.repository.get("c1").active)
        self.assertEqual(audit_records(self.s),
            [{"customer_id":"c1", "actor_id":"u-review", "reason":SECRET}])
        self.assertNotIn(SECRET, repr(self.s.bus.published))
        self.assertEqual(self.s.client.sent_messages, [])

    def test_09_accepts_exactly_five_trimmed_characters(self):
        result = self.command(reason=" abcde ")
        self.assertFalse(result.active)
        self.assertEqual(audit_records(self.s), [
            {"customer_id": "c1", "actor_id": "u-review", "reason": "abcde"}
        ])

    def test_10_audit_history_survives_reopening(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "audit.jsonl"

            first_record = {
                "customer_id": "c1",
                "actor_id": "u1",
                "reason": 'Synthetic "reason"\nsecond line',
            }
            second_record = {
                "customer_id": "c2",
                "actor_id": "u2",
                "reason": "Another synthetic reason",
            }

            # Writing closes the file before the next store opens it.
            first_store = AuditLog(path)
            first_store.deactivate_record(**first_record)

            # A fresh object must recover the record using only the path.
            reopened_store = AuditLog(path)
            self.assertEqual(reopened_store.read_records(), [first_record])

            # Appending must preserve the earlier entry.
            reopened_store.deactivate_record(**second_record)
            final_store = AuditLog(path)
            self.assertEqual(final_store.read_records(), [first_record, second_record])

if __name__ == "__main__": unittest.main()
