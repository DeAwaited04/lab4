"""DynamoDB reads and writes for a client's product catalog."""

import os

import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError


def table_name():
    return os.getenv("CATALOG_TABLE", "StorefrontProducts")


def get_table():
    return boto3.resource("dynamodb").Table(table_name())


def ensure_table():
    """Create the products table if it doesn't exist yet.

    Partition key = client_id, sort key = product_id, so one table
    holds every client's catalog and each client's products can be
    pulled with a single query.
    """
    client = boto3.client("dynamodb")
    try:
        client.describe_table(TableName=table_name())
        return False  # already existed
    except ClientError as e:
        if e.response["Error"]["Code"] != "ResourceNotFoundException":
            raise

    client.create_table(
        TableName=table_name(),
        KeySchema=[
            {"AttributeName": "client_id", "KeyType": "HASH"},
            {"AttributeName": "product_id", "KeyType": "RANGE"},
        ],
        AttributeDefinitions=[
            {"AttributeName": "client_id", "AttributeType": "S"},
            {"AttributeName": "product_id", "AttributeType": "S"},
        ],
        BillingMode="PAY_PER_REQUEST",  # no capacity to manage, free tier friendly
    )
    client.get_waiter("table_exists").wait(TableName=table_name())
    return True


def save_products(client_id, products):
    """Write every product for a client. Products removed from the config
    are deleted from the table so the site stays in sync."""
    table = get_table()
    new_ids = {p["product_id"] for p in products}
    old_ids = {p["product_id"] for p in get_products(client_id)}

    with table.batch_writer() as batch:
        for product in products:
            item = {
                "client_id": client_id,
                "product_id": product["product_id"],
                "name": product["name"],
                "description": product.get("description", ""),
                "price": product["price"],
                "image_url": product.get("image_url", ""),
                "payment_link": product["payment_link"],
            }
            batch.put_item(Item=item)
        for stale_id in old_ids - new_ids:
            batch.delete_item(Key={"client_id": client_id, "product_id": stale_id})

    return len(products), len(old_ids - new_ids)


def get_products(client_id):
    """Return all products for one client, handling DynamoDB paging."""
    table = get_table()
    items = []
    kwargs = {"KeyConditionExpression": Key("client_id").eq(client_id)}
    while True:
        response = table.query(**kwargs)
        items.extend(response["Items"])
        if "LastEvaluatedKey" not in response:
            break
        kwargs["ExclusiveStartKey"] = response["LastEvaluatedKey"]
    return items
