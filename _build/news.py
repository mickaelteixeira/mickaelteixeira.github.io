"""Tooling for a new « Actualités » article: the writing brief, the line-pattern illustration, the insertion.

Usage:
  python3 _build/news.py brief POST.txt LINKEDIN_URL [--out BRIEF.md]
  python3 _build/news.py illustration-brief POST.txt LINKEDIN_URL PISTES.md [--out BRIEF.md]
  python3 _build/news.py illustrate PHOTO.png OUT_PREFIX [--contrast 1.25] [--floor 0.1] [--centering 0.5,0.4]
  python3 _build/news.py add ARTICLE.json LIGHT.svg NIGHT.svg

Then run partage.py, build.py and verifier.py (see the README).
"""
import argparse
import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent.parent
ARTICLES = ROOT / '_build' / 'donnees' / 'articles.json'
BRIEFS = ROOT / '_build' / 'briefs'
IMAGES = ROOT / 'assets' / 'img' / 'actualites'
PARIS = ZoneInfo('Europe/Paris')
MONTHS = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre']
THEMES = {'light': ('#2f4bff', None), 'night': ('#8fa2ff', '#171717')}
REQUIRED = ['id', 'date', 'date_affichee', 'slug', 'rubrique', 'titre', 'suite', 'chapo', 'meta_description', 'temps_lecture',
            'corps', 'et_depuis', 'sources', 'linkedin_url', 'mots_cles', 'extrait_post', 'visuel_alt', 'date_heure']
BLOCKS = {'p': {'texte'}, 'h2': {'texte'}, 'liste': {'items'}, 'chiffre': {'valeur', 'libelle', 'source_url'},
          'citation': {'texte', 'auteur', 'source_libelle', 'source_url'}, 'encart': {'titre', 'texte'},
          'code': set(), 'capture': set()}


def long_date(d):
    return f'{"1er" if d.day == 1 else d.day} {MONTHS[d.month - 1]} {d.year}'


def post_metadata(linkedin_url):
    # LinkedIn activity ids carry their creation time in milliseconds in the bits above the 22 lowest.
    activity = int(re.search(r'(\d{19})', linkedin_url).group(1))
    published = datetime.fromtimestamp((activity >> 22) / 1000, PARIS).replace(microsecond=0)
    articles = json.loads(ARTICLES.read_text())
    next_id = f'A{max(int(a["id"][1:]) for a in articles) + 1:02d}'
    return {
        'id': next_id,
        'date': published.date().isoformat(),
        'date_affichee': long_date(published),
        'date_heure': published.isoformat(),
        'linkedin_url': f'https://www.linkedin.com/feed/update/urn:li:activity:{activity}/',
        'heure': f'{published.hour} h {published.minute:02d}',
        'aujourdhui': long_date(datetime.now(PARIS)),
    }, articles


def fill(template, values):
    return re.sub(r'\{\{(\w+)\}\}', lambda m: str(values[m.group(1)]), template)


def write(text, out):
    if out:
        Path(out).write_text(text)
        print(out, len(text), 'characters')
    else:
        print(text)


def cmd_brief(args):
    meta, articles = post_metadata(args.linkedin_url)
    examples = sorted(articles, key=lambda a: a['date'], reverse=True)
    picked = [a for a in examples if a['rubrique'] == args.rubrique][:2] or examples[:2]
    values = {**meta, 'post': Path(args.post).read_text().strip(), 'rubrique': args.rubrique,
              'exemples': '\n\n'.join(json.dumps(a, ensure_ascii=False, indent=1) for a in picked)}
    write(fill((BRIEFS / 'article.md').read_text(), values), args.out)


def cmd_illustration_brief(args):
    meta, articles = post_metadata(args.linkedin_url)
    values = {**meta, 'post': Path(args.post).read_text().strip(), 'pistes': Path(args.pistes).read_text().strip(),
              'visuels': '\n'.join(f'- {a["visuel_alt"].removeprefix("Trame de lignes : ")}' for a in articles),
              'script': Path(__file__).resolve()}
    write(fill((BRIEFS / 'illustration.md').read_text(), values), args.out)


def line_pattern(source, color, background=None, width=1200, height=675, step=5, cell=2, contrast=1.25, gamma=1.15,
                 floor=0.1, centering=(0.5, 0.4), thickness_min=0.6, thickness_max=2.2):
    """Render a photo as rows of horizontal dashes: dark tones give long, thick dashes, light tones nothing."""
    img = ImageOps.fit(Image.open(source).convert('L'), (width, height), centering=centering)
    img = ImageEnhance.Contrast(img).enhance(contrast).filter(ImageFilter.GaussianBlur(0.8))
    rows, columns = height // step, width // cell
    px = img.resize((columns, rows), Image.LANCZOS).load()
    dashes = []
    for r in range(rows):
        error, start, total, n = 0.0, None, 0.0, 0
        for c in range(columns + 1):
            on, v = False, 0.0
            if c < columns:
                v = max(0.0, (1 - px[c, r] / 255 - floor) / (1 - floor)) ** gamma
                target = v + error
                on = target >= 0.5
                error = target - (1.0 if on else 0.0)
            if on:
                if start is None:
                    start, total, n = c, 0.0, 0
                total += v
                n += 1
            elif start is not None:
                h = round(thickness_min + (thickness_max - thickness_min) * total / n, 2)
                w = max(1, n * cell - 0.6)
                dashes.append(f'M{start * cell} {round(r * step + (step - h) / 2, 1):g}h{w:g}v{h:g}h-{w:g}z')
                start = None
    back = f'<rect width="{width}" height="{height}" fill="{background}"/>' if background else ''
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
            f'{back}<path fill="{color}" d="{"".join(dashes)}"/></svg>')


def raster(svg, width=800):
    """Draw the SVG dashes with Pillow, for the WebP cards and the previews."""
    t = Path(svg).read_text()
    w, h = (float(x) for x in re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', t).groups())
    back = re.search(r'<rect[^>]*fill="([^"]+)"', t)
    color = re.search(r'<path[^>]*fill="([^"]+)"', t).group(1)
    k = 2
    im = Image.new('RGB', (int(w * k), int(h * k)), back.group(1) if back else '#ffffff')
    draw = ImageDraw.Draw(im)
    for x, y, a, b in re.findall(r'M([\d.]+) ([\d.]+)h([\d.]+)v([\d.]+)', t):
        x, y, a, b = (float(v) * k for v in (x, y, a, b))
        draw.rectangle([x, y, x + a, y + b], fill=color)
    return im.resize((width, round(h * width / w)), Image.LANCZOS)


def cmd_illustrate(args):
    centering = tuple(float(v) for v in args.centering.split(','))
    for theme, (color, background) in THEMES.items():
        out = Path(f'{args.out_prefix}-{theme}.svg')
        svg = line_pattern(args.photo, color, background, contrast=args.contrast, floor=args.floor, centering=centering)
        out.write_text(svg)
        raster(out).save(out.with_suffix('.png'))
        print(out, round(len(svg) / 1024), 'KB', '(over 600 KB: simplify the photo)' if len(svg) > 600_000 else '')


def check(article):
    problems = [f'missing field {k}' for k in REQUIRED if k not in article]
    for i, block in enumerate(article.get('corps', [])):
        expected = BLOCKS.get(block.get('type'))
        if expected is None:
            problems.append(f'corps[{i}]: unknown type {block.get("type")}')
        elif expected - block.keys():
            problems.append(f'corps[{i}] ({block["type"]}): missing {sorted(expected - block.keys())}')
    if not article.get('visuel_alt', '').startswith('Trame de lignes : '):
        problems.append('visuel_alt must start with « Trame de lignes : »')
    if not re.fullmatch(r'[a-z0-9]+(-[a-z0-9]+)*', article.get('slug', '')):
        problems.append('slug must be lowercase kebab-case without accents')
    return problems


def cmd_add(args):
    article = json.loads(Path(args.article).read_text())
    raw = ARTICLES.read_text()
    articles = json.loads(raw)
    problems = check(article)
    problems += [f'slug {article["slug"]} already exists' for a in articles if a['slug'] == article.get('slug')]
    problems += [f'id {article["id"]} already exists' for a in articles if a['id'] == article.get('id')]
    if problems:
        sys.exit('\n'.join(problems))
    articles = sorted([article, *articles], key=lambda a: a['date'], reverse=True)
    ARTICLES.write_text(json.dumps(articles, ensure_ascii=False, indent=1) + ('\n' if raw.endswith('\n') else ''))
    slug = article['slug']
    for source, name in ((args.light, slug), (args.night, f'{slug}-nuit')):
        shutil.copy(source, IMAGES / f'{name}.svg')
        raster(IMAGES / f'{name}.svg').save(IMAGES / f'{name}-carte.webp', 'WEBP', quality=88, method=6)
    print(f'{article["id"]} {slug} added; next: python3 _build/partage.py && python3 _build/build.py && python3 _build/verifier.py')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(required=True)
    p = sub.add_parser('brief')
    p.add_argument('post'), p.add_argument('linkedin_url'), p.add_argument('--rubrique', default='IA et métier'), p.add_argument('--out')
    p.set_defaults(run=cmd_brief)
    p = sub.add_parser('illustration-brief')
    p.add_argument('post'), p.add_argument('linkedin_url'), p.add_argument('pistes'), p.add_argument('--out')
    p.set_defaults(run=cmd_illustration_brief)
    p = sub.add_parser('illustrate')
    p.add_argument('photo'), p.add_argument('out_prefix')
    p.add_argument('--contrast', type=float, default=1.25), p.add_argument('--floor', type=float, default=0.1)
    p.add_argument('--centering', default='0.5,0.4')
    p.set_defaults(run=cmd_illustrate)
    p = sub.add_parser('add')
    p.add_argument('article'), p.add_argument('light'), p.add_argument('night')
    p.set_defaults(run=cmd_add)
    args = parser.parse_args()
    args.run(args)


if __name__ == '__main__':
    main()
