"""Renders the storefront website (HTML + CSS) from the catalog."""

import os
from datetime import date
from html import escape


def render_site(config, products):
    """Return a dict of {filename: file contents} for the website."""
    products = sorted(products, key=lambda p: p["name"].lower())
    cards = "\n".join(render_card(p) for p in products)
    if not cards:
        cards = '<p class="empty">No products yet. Check back soon!</p>'

    name = escape(config["business_name"])
    tagline = escape(config.get("tagline", ""))
    email = escape(config["contact_email"])

    index_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{name}</title>
  <link rel="stylesheet" href="styles.css">
</head>
<body>
  <header>
    <h1>{name}</h1>
    <p class="tagline">{tagline}</p>
  </header>
  <main class="grid">
{cards}
  </main>
  <footer>
    <p>Questions? Email <a href="mailto:{email}">{email}</a></p>
    <p class="small">&copy; {date.today().year} {name}</p>
  </footer>
</body>
</html>
"""

    error_html = f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8"><title>Page not found</title><link rel="stylesheet" href="styles.css"></head>
<body><header><h1>{name}</h1></header>
<main class="notfound"><p>That page doesn't exist.</p><a class="buy" href="index.html">Back to the store</a></main>
</body></html>
"""

    return {
        "index.html": index_html,
        "error.html": error_html,
        "styles.css": render_css(config.get("theme_color", "#2563eb")),
    }


def render_card(product):
    name = escape(product["name"])
    desc = escape(product.get("description", ""))
    price = f"${float(product['price']):,.2f}"
    link = escape(product["payment_link"], quote=True)
    image = product.get("image_url", "")
    img_tag = (
        f'<img src="{escape(image, quote=True)}" alt="{name}">'
        if image
        else '<div class="noimg">No image</div>'
    )
    return f"""    <article class="card">
      {img_tag}
      <h2>{name}</h2>
      <p class="desc">{desc}</p>
      <p class="price">{price}</p>
      <a class="buy" href="{link}" target="_blank" rel="noopener">Buy</a>
    </article>"""


def render_css(theme_color):
    return f"""* {{ box-sizing: border-box; }}
body {{ margin: 0; font-family: -apple-system, Helvetica, Arial, sans-serif; background: #f6f7f9; color: #1f2933; }}
header {{ background: {theme_color}; color: white; text-align: center; padding: 2.5rem 1rem; }}
header h1 {{ margin: 0; font-size: 2.2rem; }}
.tagline {{ margin: .5rem 0 0; opacity: .9; }}
.grid {{ max-width: 1100px; margin: 2rem auto; padding: 0 1rem; display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 1.25rem; }}
.card {{ background: white; border-radius: 10px; box-shadow: 0 1px 4px rgba(0,0,0,.08); padding: 1rem; display: flex; flex-direction: column; }}
.card img, .noimg {{ width: 100%; height: 180px; object-fit: cover; border-radius: 6px; background: #e5e7eb; }}
.noimg {{ display: flex; align-items: center; justify-content: center; color: #6b7280; }}
.card h2 {{ font-size: 1.15rem; margin: .8rem 0 .3rem; }}
.desc {{ flex: 1; color: #52606d; font-size: .95rem; }}
.price {{ font-weight: bold; font-size: 1.1rem; }}
.buy {{ display: inline-block; text-align: center; background: {theme_color}; color: white; text-decoration: none; padding: .6rem 1rem; border-radius: 6px; font-weight: bold; }}
.buy:hover {{ opacity: .85; }}
.empty, .notfound {{ grid-column: 1 / -1; text-align: center; padding: 2rem; }}
footer {{ text-align: center; padding: 2rem 1rem; color: #52606d; }}
.small {{ font-size: .8rem; }}
"""


def write_local(files, out_dir):
    """Save the site to a local folder so it can be previewed in a browser."""
    os.makedirs(out_dir, exist_ok=True)
    for filename, content in files.items():
        with open(os.path.join(out_dir, filename), "w", encoding="utf-8") as f:
            f.write(content)
    return os.path.join(out_dir, "index.html")
