from sqlalchemy.orm import Session

from backend.app.models import Contact, ConversationCluster


class ConversationClusterService:
    def __init__(self, db: Session):
        self.db = db

    def get_or_create_for_contact(
        self,
        contact: Contact,
        *,
        role_track: str,
        subject: str | None = None,
    ) -> ConversationCluster:
        existing = (
            self.db.query(ConversationCluster)
            .filter(
                ConversationCluster.primary_contact_id == contact.id,
                ConversationCluster.cluster_type == role_track,
            )
            .first()
        )
        if existing:
            return existing
        label_parts = [contact.full_name]
        if contact.company_name:
            label_parts.append(contact.company_name)
        if subject:
            label_parts.append(subject[:80])
        cluster = ConversationCluster(
            primary_contact_id=contact.id,
            company_name=contact.company_name,
            cluster_label=" / ".join(label_parts),
            cluster_type=role_track,
            status="active",
        )
        self.db.add(cluster)
        self.db.commit()
        self.db.refresh(cluster)
        return cluster
