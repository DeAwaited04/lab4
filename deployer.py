"""S3 website configuration and uploads."""

import json

import boto3
from botocore.exceptions import ClientError

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
}

# Older regions use "s3-website-region", newer ones use "s3-website.region"
DASH_REGIONS = {
    "us-east-1", "us-west-1", "us-west-2", "eu-west-1",
    "ap-southeast-1", "ap-southeast-2", "ap-northeast-1", "sa-east-1",
}


def check_credentials():
    """Ask STS who we are. Fails fast if the AWS keys are missing or wrong."""
    identity = boto3.client("sts").get_caller_identity()
    return identity["Account"], identity["Arn"]


def get_region():
    return boto3.session.Session().region_name or "us-east-1"


def bucket_name(client_id, account_id):
    # Bucket names are global across all of AWS, so add the account id
    return f"storefront-{client_id}-{account_id}"


def website_url(bucket, region):
    sep = "-" if region in DASH_REGIONS else "."
    return f"http://{bucket}.s3-website{sep}{region}.amazonaws.com"


def bucket_exists(bucket):
    try:
        boto3.client("s3").head_bucket(Bucket=bucket)
        return True
    except ClientError:
        return False


def create_website_bucket(bucket):
    """Create the bucket, allow public reads, and turn on website hosting."""
    s3 = boto3.client("s3")
    region = get_region()

    if not bucket_exists(bucket):
        if region == "us-east-1":
            s3.create_bucket(Bucket=bucket)
        else:
            s3.create_bucket(
                Bucket=bucket,
                CreateBucketConfiguration={"LocationConstraint": region},
            )

    # New buckets block all public access by default; a website needs it off
    s3.put_public_access_block(
        Bucket=bucket,
        PublicAccessBlockConfiguration={
            "BlockPublicAcls": False,
            "IgnorePublicAcls": False,
            "BlockPublicPolicy": False,
            "RestrictPublicBuckets": False,
        },
    )

    s3.put_bucket_website(
        Bucket=bucket,
        WebsiteConfiguration={
            "IndexDocument": {"Suffix": "index.html"},
            "ErrorDocument": {"Key": "error.html"},
        },
    )

    # Bucket policy that lets anyone read (GET) the files
    policy = {
        "Version": "2012-10-17",
        "Statement": [{
            "Sid": "PublicReadForWebsite",
            "Effect": "Allow",
            "Principal": "*",
            "Action": "s3:GetObject",
            "Resource": f"arn:aws:s3:::{bucket}/*",
        }],
    }
    s3.put_bucket_policy(Bucket=bucket, Policy=json.dumps(policy))
    return website_url(bucket, region)


def upload_site(bucket, files):
    """Upload each rendered file with the right Content-Type so the
    browser shows the page instead of downloading it."""
    s3 = boto3.client("s3")
    for filename, content in files.items():
        ext = "." + filename.rsplit(".", 1)[-1]
        s3.put_object(
            Bucket=bucket,
            Key=filename,
            Body=content.encode("utf-8"),
            ContentType=CONTENT_TYPES.get(ext, "application/octet-stream"),
            CacheControl="no-cache",  # so updates show up right away
        )
    return len(files)
