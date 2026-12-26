import os, re, html
import xml.etree.ElementTree as ET

tree = ET.parse("feed.atom")
root = tree.getroot()

os.makedirs("posts", exist_ok=True)
count = 0

def clean_blogger_content(text):
    # 1. Strip centering <div> wrappers around display math so Quarto parses Markdown math
    text = re.sub(
        r'<div[^>]*>\s*(\\\[[\s\S]*?\\\]|\$\$[\s\S]*?\$\$)\s*</div>',
        r'\n\n\1\n\n',
        text,
    )

    # 2. Convert <p>...</p> to Markdown paragraphs so inline $...$ and $$...$$ parse cleanly
    text = re.sub(r'<p(?:\s+style="text-align:\s*left;?")?\s*>', '\n\n', text)
    text = re.sub(r'</p>', '\n\n', text)

    # 3. Unescape double-encoded entities (&amp;amp;, &nbsp;, &lt;, &gt;) inside all math
    def fix_math(match):
        s = match.group(0)
        for _ in range(3):
            s = html.unescape(s)
        return s.replace("\xa0", " ")

    text = re.sub(r"\\\[[\s\S]*?\\\]", fix_math, text)
    text = re.sub(r"\$\$[\s\S]*?\$\$", fix_math, text)
    text = re.sub(r"\$[^$\n]+\$", fix_math, text)

    # 4. Standardize \[ ... \] into clean $$ ... $$ blocks
    def to_display_dollars(match):
        inner = match.group(1).strip()
        inner = re.sub(r"\n\s*\n", "\n", inner)
        return f"\n\n$$\n{inner}\n$$\n\n"

    text = re.sub(r"\\\[([\s\S]*?)\\\]", to_display_dollars, text)

    # 5. Strip Blogger's white-on-white inline styles & empty style attributes
    text = re.sub(r'\bbackground-color:\s*white\s*;?', '', text, flags=re.IGNORECASE)
    text = re.sub(r'(?<![-\w])color:\s*white\s*;?', '', text, flags=re.IGNORECASE)
    text = re.sub(r'style="\s*"', '', text)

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
