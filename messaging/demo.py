from uuid import UUID

from django.db import transaction

from connections.models import BusinessAccount, PhoneNumber
from contacts.models import ConsentRecord, Contact
from templates.models import TemplateVersion

# Stable identity prevents attaching a grant to an existing number on collision.
DEMO_CONTACT_ID = UUID("721fcddf-228d-4120-a2a9-d482e428b772")


@transaction.atomic
def seed_demo():
    account, _ = BusinessAccount.objects.get_or_create(
        provider_id="mock_account", mode="mock"
    )
    PhoneNumber.objects.get_or_create(
        account=account,
        public_id="num_demo",
        provider_id="mock_sender",
        phone="+12025550100",
    )
    contact, created = Contact.objects.get_or_create(
        pk=DEMO_CONTACT_ID, phone="+12025550123", defaults={"external_id": "party_18"}
    )
    # Consent is an event, never a desired state to restore on a rerun.
    if created:
        ConsentRecord.objects.create(
            contact=contact,
            granted=True,
            purpose="utility",
            source="seed_demo",
            evidence="synthetic-demo-grant",
        )
    TemplateVersion.objects.get_or_create(
        account=account,
        provider_id="mock_dispatch",
        name="order_dispatched",
        locale="en",
        revision=1,
        defaults={
            "category": "utility",
            "status": "approved",
            "available": True,
            "components": [
                {"type": "BODY", "text": "Order {{reference}} has been dispatched."}
            ],
        },
    )
