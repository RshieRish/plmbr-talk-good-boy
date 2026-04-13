from dataclasses import dataclass

from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.app.models import Contact, ContactAlias, ConversationCluster
from backend.app.services.conversation_cluster_service import ConversationClusterService


def normalize_email(email: str) -> str:
    return email.strip().lower()


def company_from_email(email: str) -> str:
    domain = normalize_email(email).split("@")[-1]
    base = domain.split(".")[0]
    return base.replace("-", " ").replace("_", " ").title()


def name_from_email(email: str) -> str:
    local = normalize_email(email).split("@")[0]
    return local.replace(".", " ").replace("_", " ").title()


def role_from_email(email: str, fallback: str = "unknown") -> str:
    domain = normalize_email(email).split("@")[-1]
    if domain.endswith(".vc") or "capital" in domain or "ventures" in domain or "fund" in domain:
        return "investor"
    if "clinic" in domain or "provider" in domain or "health" in domain:
        return "sales"
    return fallback


@dataclass
class ContactResolutionResult:
    contact: Contact
    cluster: ConversationCluster
    alias: ContactAlias
    created_contact: bool


class ContactResolutionService:
    def __init__(self, db: Session):
        self.db = db

    def resolve_or_create(
        self,
        *,
        email: str,
        display_name: str | None = None,
        role_track: str = "unknown",
        source: str = "gmail_backfill",
    ) -> ContactResolutionResult:
        email = normalize_email(email)
        display_name = (display_name or name_from_email(email)).strip()
        role_track = role_from_email(email, role_track)
        alias = self.db.query(ContactAlias).filter(func.lower(ContactAlias.email) == email).first()
        if alias:
            contact = self.db.get(Contact, alias.contact_id)
            cluster = ConversationClusterService(self.db).get_or_create_for_contact(contact, role_track=role_track)
            return ContactResolutionResult(contact, cluster, alias, False)

        contact = self.db.query(Contact).filter(func.lower(Contact.primary_email) == email).first()
        created_contact = False
        if contact is None:
            contact = self._find_contact_by_name_and_domain(display_name, email)
        if contact is None:
            contact = Contact(
                full_name=display_name,
                company_name=company_from_email(email),
                primary_email=email,
                contact_type=role_track,
                source=source,
                importance_score=0.75 if role_track == "investor" else 0.55,
            )
            self.db.add(contact)
            self.db.commit()
            self.db.refresh(contact)
            created_contact = True
        elif contact.contact_type == "unknown" and role_track != "unknown":
            contact.contact_type = role_track
            self.db.add(contact)
            self.db.commit()

        alias = ContactAlias(
            contact_id=contact.id,
            email=email,
            display_name=display_name,
            source=source,
            confidence=1.0 if created_contact else 0.9,
        )
        self.db.add(alias)
        self.db.commit()
        self.db.refresh(alias)
        cluster = ConversationClusterService(self.db).get_or_create_for_contact(contact, role_track=contact.contact_type)
        return ContactResolutionResult(contact, cluster, alias, created_contact)

    def resolve_by_name(self, name: str) -> Contact | None:
        clean = name.strip().lower()
        return (
            self.db.query(Contact)
            .filter(func.lower(Contact.full_name).contains(clean))
            .order_by(Contact.importance_score.desc())
            .first()
        )

    def _find_contact_by_name_and_domain(self, display_name: str, email: str) -> Contact | None:
        domain = normalize_email(email).split("@")[-1]
        name_key = display_name.strip().lower()
        for contact in self.db.query(Contact).all():
            same_name = contact.full_name.strip().lower() == name_key
            same_domain = contact.primary_email.split("@")[-1].lower() == domain
            if same_name or (same_domain and contact.company_name == company_from_email(email)):
                return contact
        return None
