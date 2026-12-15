import  json
from pathlib import Path

# Owns internal audit records separately from public events and notifications.
class AuditLog:
    def __init__(self, path):
        # The caller can choose where audit history is stored.
        self._path = Path(path)

    # Save one record containing the customer, actor, and reason.
    def deactivate_record(self, customer_id, actor_id, reason):
        record = {
            "customer_id": customer_id,
            "actor_id": actor_id,
            "reason": reason,
        }

    # Append one JSON record per line without erasing earlier history.
    # Close the file before the method returns.
        with self._path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(record) + "\n")

    def read_records(self):
        # An unused store has no history yet.
        if not self._path.exists():
            return []

        # Read the actual file rather than an object's cached list.
        with self._path.open("r", encoding="utf-8") as file:
            return [json.loads(line) for line in file]