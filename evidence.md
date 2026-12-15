# Nexus lab evidence

## Contributors and participation
Brekken Moore: code changes, added boundary test, and verified tests.

## Baseline
Pinned upstream: 75a8d145aa5bc0c92725197c0e4e9883491c542f.

Interpreter: Python 3.12.12.

Command: python -B run_lab.py

Actual output excerpt:
Ran 8 tests in 0.007s

FAILED (failures=4)

## Our design decision
A separate in-memory AuditLog owns the audit records. The lifecycle service receives this object through its constructor and calls record_deactivation(customer_id, actor_id, reason) once per accepted invocation.

The new execution order is as follows:

    1. Check auth.
    2. Find customer.
    3. Trim and validate the reason.
    4. Deactivate and save customer.
    5. Write the audit record.
    6. Publish the public event.

Validation happens before side effects. The audit write occurs before publication because notification runs synchronously and may raise an exception. If notification fails, the exception propogates while the customer remains inactive and the audit remains available.

The benefit is a clear owner for confidential records, separate from public events and notifications. The cost is another object and constructor dependency that callers must supply.

A credible alternative is storing audit records directly inside lifecycle service. That would require less wiring but combine lifecycle behavior and audit storage responsibilties.

## Actual changes
src/northstar/audit.py: added AuditLog with an in-memory list and deactivate_record() method.

src/northstar/services.py: injected the audit dependency, recorded the trimmed reason before publication, and removed the reason from the public event.

src/northstar/notifications.py: changed the deactivation message to exactly Your Atlas account has been deactivated.

lab/adapter.py: connected the audit object to the lifecycle service. audit_records() returns real records written by production code.

tests/conftest.py: supplied a fresh audit object to the lifecycle fixture.

tests/test_lifecycle_service.py: changed only the expected deactivation message, as explicitly required by R3.

lab/test_contract.py: added one boundary test while preserving the original eight checks.

The original notification described the previous requirement. Updating it was necessary because the new requirement explicitly prohibits including the reason.

## Our added behavior check
Expected behavior: a reason containing exactly five characters after trimming is accepted, and the audit stores the trimmed value.

test_09_accepts_exactly_five_trimmed_characters submits " abcde ", checks that the returned customer is inactive, and checks for exactly one audit record containing:

{"customer_id": "c1", "actor_id": "u-review", "reason": "abcde"}

This checks the valid boundary of the minimum-length rule. The existing short-reason test checks rejection below that boundary.

## Final execution evidence
Command run from nexus2:
python -B run_lab.py

Actual output:
test_01_reason_stays_out_of_public_event (test_contract.Contract.test_01_reason_stays_out_of_public_event) ... ok
test_02_customer_gets_generic_notification (test_contract.Contract.test_02_customer_gets_generic_notification) ... ok
test_03_reason_is_retained_in_internal_audit (test_contract.Contract.test_03_reason_is_retained_in_internal_audit) ... ok
test_04_success_preserves_customer_result (test_contract.Contract.test_04_success_preserves_customer_result) ... ok
test_05_denied_command_has_no_effects (test_contract.Contract.test_05_denied_command_has_no_effects) ... ok
test_06_short_reason_has_no_effects (test_contract.Contract.test_06_short_reason_has_no_effects) ... ok
test_07_missing_customer_has_no_effects (test_contract.Contract.test_07_missing_customer_has_no_effects) ... ok
test_08_notification_failure_does_not_erase_audit (test_contract.Contract.test_08_notification_failure_does_not_erase_audit) ... ok
test_09_accepts_exactly_five_trimmed_characters (test_contract.Contract.test_09_accepts_exactly_five_trimmed_characters) ... ok

----------------------------------------------------------------------
Ran 9 tests in 0.003s

OK

## Limitations and next step
Audit records exist only in memory and disappear when the process ends. This implementation does not provide durable storage or production access control. A private Python field would not provide that protection either.

The lab assumes audit writes succeed. Audit-write failure, concurrency, repeat-request deduplication, and crash recovery were not implemented or verified. Notification exceptions still propagate; retries and delivery recovery were not added.

The next verification step is to make pytest available and run the original suite. A useful additional behavior check would attach another public subscriber and verify that it never receives the confidential reason.

## Individual PR starting points
Initial claim: a separate audit collaborator can retain the reason while allowing public events and notifications to omit it.

Consequential challenge: the intermediate failures showed that changing the email message was insufficient; the public event still exposed the reason.

Current disposition: retain the separate audit owner and remove confidential data at the publication source. Accept the additional wiring and in-memory limits for this prototype.

Next check: run the original pytest suite and examine whether another public subscriber receives only the permitted event data.

## Thursday Update
The original audit stored records in memory.
Now AuditLog recieves a file path through its constructor.
deactivate_records() appends one JSON record per line, and read_records() reads the saved history. The file closes before each operation returns.

All process reamins the same, but the added benefit is that a new store can recover earlier records without receiving the old object's list. The accepted cost is dependence on a file path, disk availability, and file permissions.

## New changes
Replaced the audit’s in-memory list with JSON Lines writing and reading.
Updated build(audit_path) to supply the storage path.
Updated audit_records() to return records read from the file.
Gave each contract test a temporary directory and registered cleanup.
Updated the pytest lifecycle fixture to use its temporary-directory fixture.
Added test_10_audit_history_survives_reopening.
