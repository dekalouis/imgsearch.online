import enum


class PlanType(str, enum.Enum):
    FREE = "free"
    PRO = "pro"
    MAX = "max"


class FolderStatus(str, enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    PARTIAL = "partial"
    READY = "ready"
    ERROR = "error"


class MessageRole(str, enum.Enum):
    USER = "user"
    SYSTEM = "system"
