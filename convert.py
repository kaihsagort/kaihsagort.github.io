import os, re
import xml.etree.ElementTree as ET

tree = ET.parse("feed.atom")
root = tree.getroot()

ns = {
    "atom": "http://w3.org",
    "blogger": "http://google.com",
}

os.makedirs("posts", exist_ok=True)
count = 0

for entry in root.findall("atom:entry", ns):
    b_type = entry.find("blogger:type", ns)
    b_status = entry.find("blogger:status", ns)
    if (b_type is None or b_type.text != "POST") or (
        b_status is None or b_status.text != "LIVE"
    ):
        continue

    title = entry.find("atom:title", ns).text or "Untitled"
    date = entry.find("atom:published", ns).text[:10]
    content = entry.find("atom:content", ns).text or ""
    tags = [
        c.attrib["term"]
        for c in entry.findall("atom:category", ns)
        if "term" in c.attrib
    ]

    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-") or f"post-{count}"
    post_dir = os.path.join("posts", f"{date}-{slug}")
    os.makedirs(post_dir, exist_ok=True)

    safe_title = title.replace('"', '\\"')
    frontmatter = f'---\ntitle: "{safe_title}"\ndate: "{date}"\n'
    if tags:
        frontmatter += "categories:\n" + "\n".join(f'  - "{t}"' for t in tags) + "\n"
    frontmatter += "---\n\n"

    with open(os.path.join(post_dir, "index.qmd"), "w", encoding="utf-8") as f:
        f.write(frontmatter + content)
    count += 1

print(f"Converted {count} live posts into ./posts/")
