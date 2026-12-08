"""Loads and validates a client's config file (client.json)."""

import json
import re
from decimal import Decimal, InvalidOperation

REQUIRED_CLIENT_FIELDS = ["client_id", "business_name", "contact_email", "products"]
REQUIRED_PRODUCT_FIELDS = ["product_id", "name", "price", "payment_link"]


class ConfigError(Exception):
    """Raised when client.json is missing something or has a bad value."""


def load_config(path):
    """Read client.json and return it as a validated dictionary."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            config = json.load(f)
    except FileNotFoundError:
        raise ConfigError(f"Config file not found: {path}")
    except json.JSONDecodeError as e:
        raise ConfigError(f"{path} is not valid JSON (line {e.lineno}): {e.msg}")

    validate_config(config)
    return config


def validate_config(config):
    for field in REQUIRED_CLIENT_FIELDS:
        if field not in config or config[field] in ("", None):
            raise ConfigError(f"Missing required field: '{field}'")

    # client_id becomes part of the S3 bucket name, so it has to be bucket-safe
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,30}[a-z0-9]", config["client_id"]):
        raise ConfigError(
            "client_id must be 3-32 characters: lowercase letters, numbers and dashes only"
        )

    if "@" not in config["contact_email"]:
        raise ConfigError(f"contact_email doesn't look like an email: {config['contact_email']}")

    products = config["products"]
    if not isinstance(products, list) or len(products) == 0:
        raise ConfigError("'products' must be a list with at least one product")

    seen_ids = set()
    for i, product in enumerate(products, start=1):
        for field in REQUIRED_PRODUCT_FIELDS:
            if field not in product or product[field] in ("", None):
                raise ConfigError(f"Product #{i} is missing '{field}'")

        if product["product_id"] in seen_ids:
            raise ConfigError(f"Duplicate product_id: {product['product_id']}")
        seen_ids.add(product["product_id"])

        # DynamoDB doesn't accept floats, so prices are stored as Decimal
        try:
            product["price"] = Decimal(str(product["price"]))
        except InvalidOperation:
            raise ConfigError(f"Product '{product['name']}' has an invalid price")
        if product["price"] < 0:
            raise ConfigError(f"Product '{product['name']}' has a negative price")

        if not product["payment_link"].startswith("https://"):
            raise ConfigError(f"Product '{product['name']}' payment_link must start with https://")

        product.setdefault("description", "")
        product.setdefault("image_url", "")

    config.setdefault("tagline", "")
    config.setdefault("theme_color", "#2563eb")
