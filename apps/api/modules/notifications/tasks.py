from contextlib import suppress
from datetime import timedelta
from smtplib import SMTPDataError, SMTPRecipientsRefused, SMTPSenderRefused

from celery import shared_task
from django.conf import settings
from django.core import signing
from django.core.mail import EmailMultiAlternatives, get_connection
from django.core.management import call_command
from django.db import transaction
from django.template.loader import render_to_string
from django.utils.timezone import now

from modules.accounts.models import User
from modules.accounts.services import build_password_reset_link, reset_fingerprint
from modules.campaigns.models import Campaign, Status
from modules.leads.models import CONFIRMED, Lead

from .models import Delivery

RETENTION = timedelta(days=180)


def audience(campaign):
    return campaign.leads.filter(
        reservation__in=CONFIRMED,
        consent_version=2,
        launch_opt_in=True,
        unsubscribed_at=None,
        consented_at__gt=now() - RETENTION,
    )


@transaction.atomic
def expand():
    campaign = (
        Campaign.objects.select_for_update(skip_locked=True)
        .filter(notify_at__lte=now(), announced_at=None)
        .order_by("notify_at")
        .first()
    )
    if not campaign:
        return False
    if campaign.status == Status.ACTIVE and campaign.public_key:
        recipients = (
            audience(campaign)
            .filter(consented_at__lte=campaign.notify_at)
            .exclude(paid_at__gt=campaign.notify_at)
        )
        Delivery.objects.bulk_create(
            [Delivery(kind="launch", lead_id=pk) for pk in recipients.values_list("pk", flat=True)],
            batch_size=500,
        )
        campaign.announced_at = now()
    campaign.notify_at = None
    campaign.save(update_fields=["notify_at", "announced_at"])
    return True


def compose(job):
    url = settings.FRONTEND_URL.rstrip("/")
    link = ""
    if job.kind == "reset":
        user = User.objects.select_for_update().filter(pk=job.user_id, is_active=True).first()
        if (
            not user
            or not user.has_usable_password()
            or reset_fingerprint(user) != job.fingerprint
            or now() - job.created >= timedelta(seconds=settings.PASSWORD_RESET_TIMEOUT)
        ):
            return None
        recipient = user.email
        subject = "Reset your Waitlify password"
        body = "Choose a new password. Ignore this request if you did not make it."
        action = "Reset password"
        link = build_password_reset_link(user)
    else:
        lead = (
            Lead.objects.select_related("campaign")
            .select_for_update()
            .filter(
                pk=job.lead_id,
                campaign__status=Status.ACTIVE,
                campaign__public_key__isnull=False,
                reservation__in=CONFIRMED,
                consent_version=2,
                consented_at__gt=now() - RETENTION,
            )
            .first()
        )
        if not lead:
            return None
        recipient = lead.email
        subject = "Waitlist registration received"
        body = f"We received your registration for {lead.campaign.brand}."
        action = "Unsubscribe from launch email"
        if job.kind == "launch":
            if not lead.campaign.announced_at or not lead.launch_opt_in or lead.unsubscribed_at:
                return None
            subject = "Campaign launch"
            body = f"{lead.campaign.brand} has launched. Thank you for joining the waitlist."
        if lead.launch_opt_in and not lead.unsubscribed_at:
            token = signing.dumps(str(lead.pk), salt="launch-unsubscribe")
            link = f"{url}/unsubscribe#{token}"
    context = {"subject": subject, "body": body, "action": action, "link": link}
    message = EmailMultiAlternatives(
        subject, render_to_string("mail/message.txt", context), to=[recipient]
    )
    message.attach_alternative(render_to_string("mail/message.html", context), "text/html")
    return message


@transaction.atomic
def claim():
    job = (
        Delivery.objects.select_for_update(skip_locked=True)
        .filter(state="pending", due__lte=now())
        .order_by("due")
        .first()
    )
    if job:
        job.state = "sending"
        job.due = now() + timedelta(minutes=5)
        job.attempts += 1
        job.save()
        return job.pk
    return None


def submit(message):
    connection = get_connection()
    try:
        connection.open()
    except Exception:
        return "pending"
    try:
        message.connection = connection
        return "sent" if message.send() == 1 else "failed"
    except (SMTPDataError, SMTPSenderRefused) as error:
        return "pending" if 400 <= error.smtp_code < 500 else "failed"
    except SMTPRecipientsRefused as error:
        return "pending" if any(400 <= v[0] < 500 for v in error.recipients.values()) else "failed"
    except Exception:
        # SMTP might already have accepted DATA. Never retry an unknown outcome.
        return "unknown"
    finally:
        with suppress(Exception):
            connection.close()


@transaction.atomic
def deliver(pk):
    job = Delivery.objects.select_for_update().filter(pk=pk, state="sending").first()
    if not job:
        return
    message = compose(job)
    job.state = submit(message) if message else "skipped"
    if job.state == "pending":
        if job.attempts >= 4:
            job.state = "failed"
        else:
            job.due = now() + timedelta(seconds=30 * 2 ** (job.attempts - 1))
    job.save(update_fields=["state", "due"])


@shared_task(name="mail.drain")
def drain():
    Delivery.objects.filter(state="sending", due__lte=now()).update(state="unknown")
    for _ in range(10):
        if not expand():
            break
    for _ in range(50):
        pk = claim()
        if not pk:
            break
        deliver(pk)


@shared_task(name="mail.purge")
def purge():
    call_command("purge_leads")
    Delivery.objects.filter(kind="reset", created__lt=now() - timedelta(days=1)).delete()
