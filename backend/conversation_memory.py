from datetime import datetime

from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    DateTime,
    JSON,
    Index,
)

from backend.database import Base, engine


class ConversationMessage(Base):
    __tablename__ = "conversation_messages"

    id = Column(Integer, primary_key=True, index=True)

    conversation_id = Column(
        String(100),
        nullable=False,
        index=True
    )

    message = Column(Text, nullable=False)

    preferences = Column(JSON, nullable=False)

    response = Column(JSON, nullable=True)

    created_at = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False
    )


# Create only the conversation memory table.
def initialize_conversation_memory():
    Base.metadata.create_all(
        bind=engine,
        tables=[ConversationMessage.__table__]
    )


def get_previous_preferences(db, conversation_id):
    initialize_conversation_memory()

    previous = (
        db.query(ConversationMessage)
        .filter(
            ConversationMessage.conversation_id == conversation_id
        )
        .order_by(ConversationMessage.id.desc())
        .first()
    )

    if previous:
        return previous.preferences

    return {}


def save_conversation(
    db,
    conversation_id,
    message,
    preferences,
    response
):
    initialize_conversation_memory()

    record = ConversationMessage(
        conversation_id=conversation_id,
        message=message,
        preferences=preferences,
        response=response
    )

    db.add(record)
    db.commit()

    return record 