import os, re, html
import xml.etree.ElementTree as ET

tree = ET.parse("feed.atom")
root = tree.getroot()

os.makedirs("posts", exist_ok=True)
count = 0

def clean_blogger_content(text):
    # 1. Unescape HTML entities (&amp;, &nbsp;, &lt;, &gt;) inside inline $...$ and display \[...\] / $$...$$ math
    def fix_math(match):
        s = html.unescape(match.group(0))
        return s.replace("\xa0", " ")

    text = re.sub(r"\\\[[\s\S]*?\\\]", fix_math, text)
    text = re.sub(r"\$\$[\s\S]*?\$\$", fix_math, text)
    text = re.sub(r"\$[^$\n]+\$", fix_math, text)

    # 2. Convert \[ ... \] to $$ ... $$ so Quarto never strips the backslashes into [ ... ]
    text = re.sub(r"\\\[\s*", "\n$$\n", text)
    text = re.sub(r"\s*\\\]", "\n$$\n", text)

    # 3. Remove Blogger's white-on-white inline styles so links show up on light themes
    text = re.sub(r'style="[^"]*color:\s*white;[^"]*"', "", text)
    text = re.sub(r'style="[^"]*background-color:\s*white;[^"]*"', "", text)

    return text

for entry in root.findall("{*}entry"):
    b_type = entry.find("{*}type")
    b_status = entry.find("{*}status")
    if (b_type is None or b_type.text != "POST") or (
        b_status is None or b_status.text != "LIVE"
    ):
        continue

    title = entry.find("{*}title").text or "Untitled"
    date = entry.find("{*}published").text[:10]
    raw_content = entry.find("{*}content").text or ""
    content = clean_blogger_content(raw_content)

    tags = [
        c.attrib["term"]
        for c in entry.findall("{*}category")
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
