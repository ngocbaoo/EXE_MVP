from enum import Enum

class SessionStatus(str, Enum):
    CREATED = "CREATED"
    CV_UPLOADED = "CV_UPLOADED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"

class IntentType(str, Enum):
    GREETING = "GREETING"
    FOLLOW_UP = "FOLLOW_UP"
    NEW_TOPIC = "NEW_TOPIC"
    CHALLENGE = "CHALLENGE"
    CLOSING = "CLOSING"

class FocusArea(str, Enum):
    TECHNICAL = "TECHNICAL"
    BEHAVIORAL = "BEHAVIORAL"
    EXPERIENCE = "EXPERIENCE"
    CULTURE_FIT = "CULTURE_FIT"
