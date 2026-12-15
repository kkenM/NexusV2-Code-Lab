"""Lab wiring, not upstream Nexus code. Adapt this to your design.
Do not manufacture audit records in this adapter: production code must write them.
"""
from types import SimpleNamespace
from northstar.auth import AuthorizationService
from northstar.events import EventBus
from northstar.models import Customer
from northstar.notifications import NotificationClient, CustomerNotificationSubscriber
from northstar.repository import InMemoryCustomerRepository
from northstar.services import CustomerLifecycleService
from northstar.audit import AuditLog


def build(audit_path):
    repository = InMemoryCustomerRepository()
    repository.save(Customer("c1", "Case Customer", "case@example.com"))
    bus = EventBus()
    client = NotificationClient()
    bus.subscribe(CustomerNotificationSubscriber(client))

    # Connect file storage to the real deactivation operation.
    audit = AuditLog(audit_path)
    lifecycle = CustomerLifecycleService(repository, AuthorizationService(), bus, audit)
    
    return SimpleNamespace(
        repository=repository,
        bus=bus,
        client=client,
        lifecycle=lifecycle,
        audit=audit,
    )

def audit_records(system):
    # Return a list of mappings with customer_id, actor_id, reason.
    # Map your real audit objects here if necessary. Never synthesize the answer.
    return system.audit.read_records()
