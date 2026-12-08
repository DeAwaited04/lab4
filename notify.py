"""Emails the client their storefront link using Amazon SES."""

import os

import boto3
from botocore.exceptions import ClientError


def send_launch_email(config, url):
    """Send the site link to the client. Returns (True, message_id) on
    success or (False, reason) if SES refuses, so the deploy still finishes."""
    sender = os.getenv("SENDER_EMAIL")
    if not sender:
        return False, "SENDER_EMAIL is not set in .env"

    name = config["business_name"]
    subject = f"Your storefront for {name} is live!"
    text = (
        f"Hi,\n\nYour new storefront for {name} is up and running:\n\n{url}\n\n"
        f"Each product has a Buy button that goes straight to its payment page.\n"
        f"Reply to this email if you'd like any changes.\n"
    )
    html = (
        f"<p>Hi,</p><p>Your new storefront for <strong>{name}</strong> is up and running:</p>"
        f'<p><a href="{url}">{url}</a></p>'
        f"<p>Each product has a Buy button that goes straight to its payment page.<br>"
        f"Reply to this email if you'd like any changes.</p>"
    )

    try:
        response = boto3.client("ses").send_email(
            Source=sender,
            Destination={"ToAddresses": [config["contact_email"]]},
            Message={
                "Subject": {"Data": subject},
                "Body": {"Text": {"Data": text}, "Html": {"Data": html}},
            },
        )
        return True, response["MessageId"]
    except ClientError as e:
        # Most common: SES sandbox, where both addresses must be verified
        return False, e.response["Error"]["Message"]
