from sqlalchemy.orm import Session

from backend.app.models import KnowledgeEntry


class KnowledgeService:
    def __init__(self, db: Session):
        self.db = db

    def upsert(self, *, category: str, key: str, value: str, source: str = "system") -> KnowledgeEntry:
        entry = (
            self.db.query(KnowledgeEntry)
            .filter(KnowledgeEntry.category == category, KnowledgeEntry.key == key)
            .first()
        )
        if entry is None:
            entry = KnowledgeEntry(category=category, key=key, value=value, source=source, verified=False)
        else:
            entry.value = value
            entry.source = source
        self.db.add(entry)
        self.db.commit()
        self.db.refresh(entry)
        return entry
