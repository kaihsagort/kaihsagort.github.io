import os, re, html
import xml.etree.ElementTree as ET

tree = ET.parse("feed.atom")
root = tree.getroot()

os.makedirs("posts", exist_ok=True)
posts_index = []

def clean_blogger_content(text):
    text = re.sub(
        r'<div[^>]*>\s*(\\\[[\s\S]*?\\\]|\$\$[\s\S]*?\$\$)\s*</div>',
        r'\n\n\1\n\n',
        text,
    )
    text = re.sub(r'<p(?:\s+style="text-align:\s*left;?")?\s*>', '\n\n', text)
    text = re.sub(r'</p>', '\n\n', text)

    def fix_math(match):
        s = match.group(0)
        for _ in range(3):
            s = html.unescape(s)
        return s.replace("\xa0", " ")

    text = re.sub(r"\\\[[\s\S]*?\\\]", fix_math, text)
    text = re.sub(r"\$\$[\s\S]*?\$\$", fix_math, text)
    text = re.sub(r"\$[^$\n]+\$", fix_math, text)

    def to_display_dollars(match):
        inner = match.group(1).strip()
        inner = re.sub(r"\n\s*\n", "\n", inner)
        return f"\n\n$$\n{inner}\n$$\n\n"

    text = re.sub(r"\\\[([\s\S]*?)\\\]", to_display_dollars, text)

    text = re.sub(r'\bbackground-color:\s*white\s*;?', '', text, flags=re.IGNORECASE)
    text = re.sub(r'(?<![-\w])color:\s*white\s*;?', '', text, flags=re.IGNORECASE)
    text = re.sub(r'style="\s*"', '', text)
    return text

count = 0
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

    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-") or f"post-{count}"
    folder = f"{date}-{slug}"
    post_dir = os.path.join("posts", folder)
    os.makedirs(post_dir, exist_ok=True)

    safe_title = title.replace('"', '\\"')
    frontmatter = f'---\ntitle: "{safe_title}"\ndate: "{date}"\n---\n\n'

    with open(os.path.join(post_dir, "index.qmd"), "w", encoding="utf-8") as f:
        f.write(frontmatter + content)

    posts_index.append((date, title, f"posts/{folder}/index.qmd"))
    count += 1

# Sort newest first and write a plain, zero-widget bullet list to index.qmd
posts_index.sort(key=lambda x: x[0], reverse=True)
with open("index.qmd", "w", encoding="utf-8") as f:
    f.write("---\ntitle: \"\"\n---\n\n")
    for date, title, path in posts_index:
        f.write(f"* `{date}` — [{title}]({path})\n")

print(f"Converted {count} live posts and generated plain index.qmd")
