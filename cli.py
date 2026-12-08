"""Storefront Launcher - command-line entry point.

Usage:
    python cli.py preview data/client.json   build the site locally (no AWS)
    python cli.py deploy  data/client.json   first launch: store, build, host, email
    python cli.py update  data/client.json   push product changes to a live site
    python cli.py status  <client_id>        show what's stored and where it's hosted
"""

import argparse
import os
import sys

from dotenv import load_dotenv

# Load AWS keys/region from .env BEFORE any boto3 client is created
load_dotenv()

from botocore.exceptions import ClientError, NoCredentialsError  # noqa: E402

import catalog  # noqa: E402
import deployer  # noqa: E402
import notify  # noqa: E402
import siteBuilder  # noqa: E402
from config import ConfigError, load_config  # noqa: E402


def step(msg):
    print(f"  -> {msg}")


def cmd_preview(args):
    config = load_config(args.config)
    files = siteBuilder.render_site(config, config["products"])
    out_dir = os.path.join("build", config["client_id"])
    path = siteBuilder.write_local(files, out_dir)
    print(f"Preview built for {config['business_name']} ({len(config['products'])} products)")
    print(f"Open it with:  open {path}")


def publish(config, account_id):
    """Shared by deploy and update: save -> read back -> build -> upload."""
    client_id = config["client_id"]

    created = catalog.ensure_table()
    step(f"DynamoDB table '{catalog.table_name()}' " + ("created" if created else "ready"))

    saved, removed = catalog.save_products(client_id, config["products"])
    step(f"Saved {saved} products" + (f", removed {removed} old ones" if removed else ""))

    # Build the site from what's actually in DynamoDB, not the local file
    products = catalog.get_products(client_id)
    step(f"Read back {len(products)} products from DynamoDB")

    files = siteBuilder.render_site(config, products)
    siteBuilder.write_local(files, os.path.join("build", client_id))

    bucket = deployer.bucket_name(client_id, account_id)
    return bucket, files


def cmd_deploy(args):
    config = load_config(args.config)
    print(f"Deploying storefront for {config['business_name']}...")

    account_id, arn = deployer.check_credentials()
    step(f"AWS credentials OK ({arn})")

    bucket, files = publish(config, account_id)

    url = deployer.create_website_bucket(bucket)
    step(f"Bucket '{bucket}' set up for public website hosting")

    count = deployer.upload_site(bucket, files)
    step(f"Uploaded {count} files")

    if args.no_email:
        step("Skipped email (--no-email)")
    else:
        ok, detail = notify.send_launch_email(config, url)
        if ok:
            step(f"Emailed {config['contact_email']} (message id {detail})")
        else:
            step(f"Email not sent: {detail}")

    print(f"\nLive at: {url}")


def cmd_update(args):
    config = load_config(args.config)
    print(f"Updating storefront for {config['business_name']}...")

    account_id, _ = deployer.check_credentials()
    if not deployer.bucket_exists(deployer.bucket_name(config["client_id"], account_id)):
        print(f"No site found for '{config['client_id']}'. Run deploy first.")
        sys.exit(1)

    bucket, files = publish(config, account_id)
    count = deployer.upload_site(bucket, files)
    step(f"Uploaded {count} files")
    print(f"\nUpdated: {deployer.website_url(bucket, deployer.get_region())}")


def cmd_status(args):
    client_id = args.client_id
    account_id, _ = deployer.check_credentials()

    try:
        products = catalog.get_products(client_id)
    except ClientError as e:
        if e.response["Error"]["Code"] == "ResourceNotFoundException":
            products = []
        else:
            raise

    bucket = deployer.bucket_name(client_id, account_id)
    live = deployer.bucket_exists(bucket)

    print(f"Client:   {client_id}")
    print(f"Products: {len(products)}")
    for p in sorted(products, key=lambda p: p["name"].lower()):
        print(f"   - {p['name']:<30} ${float(p['price']):>8,.2f}")
    print(f"Bucket:   {bucket} ({'exists' if live else 'not created'})")
    if live:
        print(f"URL:      {deployer.website_url(bucket, deployer.get_region())}")


def main():
    parser = argparse.ArgumentParser(description="Storefront Launcher")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("preview", help="build the site locally without AWS")
    p.add_argument("config")
    p.set_defaults(func=cmd_preview)

    p = sub.add_parser("deploy", help="launch a new client storefront")
    p.add_argument("config")
    p.add_argument("--no-email", action="store_true", help="don't email the client")
    p.set_defaults(func=cmd_deploy)

    p = sub.add_parser("update", help="push catalog changes to a live site")
    p.add_argument("config")
    p.set_defaults(func=cmd_update)

    p = sub.add_parser("status", help="show a client's catalog and site")
    p.add_argument("client_id")
    p.set_defaults(func=cmd_status)

    args = parser.parse_args()
    try:
        args.func(args)
    except ConfigError as e:
        print(f"Config error: {e}")
        sys.exit(1)
    except NoCredentialsError:
        print("AWS credentials not found. Add them to your .env file (see .env.example).")
        sys.exit(1)
    except ClientError as e:
        err = e.response["Error"]
        print(f"AWS error ({err['Code']}): {err['Message']}")
        sys.exit(1)


if __name__ == "__main__":
    main()
