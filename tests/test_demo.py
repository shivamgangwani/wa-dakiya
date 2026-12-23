from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import DatabaseError, IntegrityError, transaction

from connections.models import BusinessAccount, Credential, PhoneNumber
from contacts.models import ConsentRecord, Contact
from messaging.models import Message
from templates.models import TemplateVersion

pytestmark = pytest.mark.django_db


def seed():
    output = StringIO()
    call_command("seed_demo", stdout=output)
    assert "+1202" not in output.getvalue()


def test_repeat_seed_is_identical_and_offline():
    models = [BusinessAccount, PhoneNumber, Contact, ConsentRecord, TemplateVersion]
    seed()
    original = [model.objects.values().get() for model in models]
    seed()
    assert [model.objects.values().get() for model in models] == original
    account = BusinessAccount.objects.get(mode="mock")
    PhoneNumber.objects.get(account=account, public_id="num_demo", phone="+12025550100")
    contact = Contact.objects.get(phone="+12025550123", external_id="party_18")
    ConsentRecord.objects.get(contact=contact, granted=True, purpose="utility")
    TemplateVersion.objects.get(
        account=account,
        name="order_dispatched",
        locale="en",
        status="approved",
        available=True,
    )
    assert not Message.objects.exists()
    assert not Credential.objects.exists()


def test_collision_does_not_grant_consent_or_leave_partial_seed():
    Contact.objects.create(phone="+12025550123")
    with pytest.raises(CommandError):
        seed()
    assert not ConsentRecord.objects.exists()
    assert not BusinessAccount.objects.exists()


def test_reseed_preserves_withdrawal_and_template_disable():
    seed()
    ConsentRecord.objects.create(
        contact=Contact.objects.get(),
        granted=False,
        source="test",
        purpose="utility",
        evidence="test-withdrawal",
    )
    TemplateVersion.objects.update(available=False)
    seed()
    assert list(
        ConsentRecord.objects.order_by("pk").values_list("granted", flat=True)
    ) == [True, False]
    assert not TemplateVersion.objects.get().available


def test_postgres_consent_history_is_append_only():
    seed()
    with pytest.raises(DatabaseError), transaction.atomic():
        ConsentRecord.objects.update(granted=False)
    with pytest.raises(DatabaseError), transaction.atomic():
        ConsentRecord.objects.all().delete()


def test_contact_keys():
    Contact.objects.create(phone="+12025550101", external_id="shared")
    Contact.objects.create(phone="+12025550102", external_id="shared")
    for phone in ["+12025550101", "2025550101", "+012345"]:
        with pytest.raises(IntegrityError), transaction.atomic():
            Contact.objects.create(phone=phone)


def test_sender_template_and_message_keys():
    seed()
    sender = PhoneNumber.objects.get()
    template = TemplateVersion.objects.get()
    with pytest.raises(IntegrityError), transaction.atomic():
        PhoneNumber.objects.create(
            account=sender.account,
            provider_id=sender.provider_id,
            phone="+12025550101",
            public_id="other",
        )
    with pytest.raises(IntegrityError), transaction.atomic():
        TemplateVersion.objects.create(
            account=sender.account,
            provider_id=template.provider_id,
            name=template.name,
            locale=template.locale,
            revision=template.revision,
        )
    fields = {"sender": sender, "contact": Contact.objects.get(), "template": template}
    Message.objects.create(**fields)
    Message.objects.create(**fields)
    Message.objects.create(**fields, provider_id="mock-1")
    with pytest.raises(IntegrityError), transaction.atomic():
        Message.objects.create(**fields, provider_id="mock-1")
    other = PhoneNumber.objects.create(
        account=sender.account,
        provider_id="other",
        phone="+12025550101",
        public_id="other",
    )
    Message.objects.create(**(fields | {"sender": other}), provider_id="mock-1")
