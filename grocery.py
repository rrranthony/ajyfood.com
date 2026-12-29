"""Turn ingredient lines into grocery items, at build time.

grocery-items.txt says what each ingredient is called at the store, which
section it's in and how it's sold. This file reads that and parses every
ingredient line into {key, unit, quantity}; grocery.js adds them up, scales
them and rounds up to packages in the browser.

    python3 grocery.py            list anything that needs a catalog entry
    python3 grocery.py <slug>     show how a recipe's lines were read
"""
import html
import json
import re
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ITEMS_FILE = ROOT / "grocery-items.txt"
SKIP_SECTION = "Not bought"

NUMBER = r"(?:\d+ \d+/\d+|\d+/\d+|\d+(?:\.\d+)?)"
VOLUME = {"teaspoon": 1, "tablespoon": 3, "cup": 48, "quart": 192}
WEIGHT = {"ounce": 1, "pound": 16}
PACKS = ("can", "bag", "jar", "container", "package", "block", "ball")
COUNTS = ("clove", "bunch", "head", "stalk", "slice", "piece")
UNIT = re.compile(
    r"(?:(?:small|medium|large) )?(" + "|".join([*VOLUME, *WEIGHT, *PACKS, *COUNTS]) + r")(?:e?s)?\b"
)
HOLDS = {"cup": ("tsp", 48), "tbsp": ("tsp", 3)}

# Lines that name several things to buy. Each part is read as its own line.
SEVERAL = {
    "Sour cream, hot sauce, or tortilla chips (optional, for serving)":
        ["Sour cream", "Hot sauce", "Tortilla chips"],
    "Sour cream, cheese, chips (for topping)": ["Sour cream", "Cheddar", "Tortilla chips"],
    "Sliced black olives, feta cheese, or artichoke hearts (optional, for topping)":
        ["Black olives", "Feta", "Artichoke hearts"],
    "Lemongrass and makrut lime leaves (optional)": ["Lemongrass", "Makrut lime leaves"],
}


def value(text):
    return sum(Fraction(part) for part in text.split())


def load_items():
    """Returns the section names in store order and {key: item}."""
    sections, items = [], {}
    for number, line in enumerate(ITEMS_FILE.read_text(encoding="utf-8").splitlines(), 1):
        if line.startswith("## "):
            sections.append(line[3:].strip())
        elif line.strip() and not line.startswith("#"):
            parts = [part.strip() for part in line.split("|")]
            if len(parts) != 4 or not sections:
                raise ValueError(f"{ITEMS_FILE.name} line {number}: expected 4 parts under a section")
            name, words, sold, holds = parts
            if name in items:
                raise ValueError(f"{ITEMS_FILE.name} line {number}: {name} is listed twice")
            covers = {}
            for pair in holds.split():
                unit, amount = pair.split("=")
                base, size = HOLDS.get(unit, (unit, 1))
                covers[base] = float(amount) * size
            items[name] = {
                "section": len(sections) - 1,
                "sold": sold,
                "holds": covers,
                "words": [w.strip().lower() for w in (words or name).split(",")],
            }
    return sections, items


SECTIONS, ITEMS = load_items()
PHRASES = sorted(
    ((phrase, key) for key, item in ITEMS.items() for phrase in item["words"]),
    key=lambda pair: -len(pair[0]),
)


def find_item(text):
    """The item whose longest phrase appears in the text, looking before the first comma first."""
    text = re.sub(r"\([^)]*\)", " ", text).lower()
    for part in (text.split(",")[0], text):
        for phrase, key in PHRASES:
            if re.search(rf"(?<![\w-]){re.escape(phrase)}(?:e?s)?(?![\w-])", part):
                return key
    return None


def read_amount(line):
    """(quantity, unit, package size in ounces). Quantity 0 with unit "some" means no amount."""
    line = re.sub(r"^Half an? ", "1/2 ", line)
    squeezed = re.match(rf"(Juice|Zest) of ({NUMBER})", line)
    if squeezed:
        return value(squeezed[2]), "zest" if squeezed[1] == "Zest" else "each", None
    sized = re.match(rf"({NUMBER}) (\d+(?:\.\d+)?)-oz ({'|'.join(PACKS)})s?\b", line)
    if sized:
        return value(sized[1]), "pack", float(sized[2])
    # "1/4 cup plus 3 tablespoons water", "1/4 plus 1/8 teaspoon black pepper"
    both = re.match(rf"({NUMBER}) (?:(\w+?)s? )?plus ({NUMBER}) (\w+?)s? ", line)
    if both and both[4] in VOLUME:
        size = VOLUME[both[4]]
        return value(both[1]) * VOLUME.get(both[2], size) + value(both[3]) * size, "tsp", None
    # A range buys for its upper end.
    amount = re.match(rf"({NUMBER})(?: to ({NUMBER}))? (?:\d+-inch )?", line)
    if not amount:
        return Fraction(0), "some", None
    quantity = value(amount[2] or amount[1])
    unit = UNIT.match(line, amount.end())
    word = unit[1] if unit else "each"
    if word in VOLUME:
        quantity, word = quantity * VOLUME[word], "tsp"
        if " zest" in line:  # about a tablespoon of zest per lemon
            quantity, word = quantity / 3, "zest"
    elif word in WEIGHT:
        quantity, word = quantity * WEIGHT[word], "oz"
    elif word in PACKS:
        word = "pack"
    return quantity, word, None


def read_line(line):
    """The things to buy for one ingredient line; empty for water. None if not in the catalog."""
    found = []
    for part in SEVERAL.get(line, [line]):
        key = find_item(part)
        if key is None:
            return None
        if SECTIONS[ITEMS[key]["section"]] == SKIP_SECTION:
            continue
        quantity, unit, size = read_amount(part)
        entry = {"key": key, "q": round(float(quantity), 4), "u": unit}
        if size:
            entry["size"] = size
        found.append(entry)
    return found


def problem(entry):
    """What the catalog is missing for the page to work out what to buy, or None."""
    item, unit = ITEMS[entry["key"]], entry["u"]
    if unit in ("some", "pack", "zest") or unit in item["holds"]:
        return None
    if unit == "each" and (not item["sold"] or item["sold"] == "weight" or not item["holds"]):
        return None
    if unit == "oz" and item["sold"] == "weight" or unit == item["sold"].split(" ")[0]:
        return None
    return f"no '{unit}' amount in {ITEMS_FILE.name} for {entry['key']!r}"


def read_recipe(lines, name):
    """One record per ingredient line, in order. A line's id is its text, so saved
    lists survive edits elsewhere in the recipe; repeats get a number."""
    records, seen = [], {}
    for line in lines:
        seen[line] = seen.get(line, 0) + 1
        items = read_line(line)
        if items is None:
            print(f"WARNING: {name}: not in {ITEMS_FILE.name}: {line!r}")
            plain = re.sub(r"\([^)]*\)", "", line).split(",")[0].strip()
            items = [{"key": plain, "q": 0, "u": "some"}]
        for entry in items:
            if entry["key"] in ITEMS and problem(entry):
                print(f"WARNING: {name}: {problem(entry)}: {line!r}")
        records.append({
            "id": line if seen[line] == 1 else f"{line} #{seen[line]}",
            "text": line,
            "optional": "optional" in line,
            "items": items,
        })
    return records


TOOLS = """<h2>Ingredients</h2>
<div class="check-tools" data-slug="{slug}" hidden>
<button type="button" data-mode="shop">Grocery list</button>
<button type="button" data-mode="gather">Check off</button>
<div class="check-bar" hidden><p role="status"></p><button type="button" class="quiet">Cancel</button><button type="button" class="main"></button></div>
</div>"""


# Sits above the Ingredients heading, so it doesn't read as part of that list.
MEASURES = """<div class="measure-tools" hidden>
<button type="button" class="measures-toggle" aria-expanded="false" aria-controls="measures">Measuring cups &amp; spoons</button>
{panel}
</div>
"""


def add_checklist(body, records, slug, measures=""):
    """Tag each ingredient on a recipe page with its id and add the buttons.
    `measures` is the list from measure.py, or "" for no button."""
    before, heading, rest = body.partition("<h2>Ingredients</h2>")
    ingredients, next_heading, after = rest.partition("<h2>")
    if not heading or ingredients.count("<li>") != len(records):
        print(f"WARNING: {slug}: ingredient list not recognized, so no grocery buttons")
        return body
    waiting = iter(records)

    def tag(_):
        record = next(waiting)
        buy = "" if record["items"] else " data-skip"
        return f'<li data-line="{html.escape(record["id"])}"{buy}>'

    ingredients = re.sub("<li>", tag, ingredients)
    return before + (MEASURES.format(panel=measures) if measures else "") + TOOLS.format(slug=slug) + ingredients + next_heading + after


GROCERY_BODY = """<main class="groceries">
<h1>Grocery list</h1>
<div class="recipe-pills" role="group" aria-label="Recipes on this list"></div>
<p class="pill-hint" hidden>Tap a recipe to leave it out or bring it back.</p>
<button type="button" class="pick-toggle" aria-expanded="false" aria-controls="picker">Choose recipes</button>
<div class="picker" id="picker" hidden>
<input type="search" placeholder="Find a recipe" aria-label="Find a recipe" autocomplete="off">
<ul></ul>
</div>
<div class="list"></div>
<form class="add-item"><input type="text" placeholder="Add something else" aria-label="Add something else" autocomplete="off"><button type="submit">Add</button></form>
<details class="skipped" hidden><summary></summary><ul></ul></details>
<p class="list-actions" hidden><button type="button" class="clear">Clear list</button></p>
<noscript><p>The grocery list needs JavaScript.</p></noscript>
</main>
"""


def grocery_page(recipes):
    """The page body and its data. recipes: [(title, slug, records)] in title order."""
    data = {
        "sections": SECTIONS,
        "items": {k: {n: v[n] for n in ("section", "sold", "holds")} for k, v in ITEMS.items()},
        "recipes": [{"title": t, "slug": s, "lines": r} for t, s, r in recipes],
    }
    # "<" is escaped so no recipe text can close the script tag early.
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return GROCERY_BODY + f'<script type="application/json" id="grocery-data">{text}</script>'


if __name__ == "__main__":
    import sys

    from build import ingredient_lines, recipe_sources

    wanted = sys.argv[1:]
    for source in recipe_sources():
        if wanted and source.stem not in wanted:
            continue
        records = read_recipe(ingredient_lines(source.read_text(encoding="utf-8")), source.stem)
        if wanted:
            print(f"== {source.stem}")
            for record in records:
                read = "; ".join(f"{i['key']} [{i['q']:g} {i['u']}{' ' + format(i['size'], 'g') + ' oz' if 'size' in i else ''}]"
                                 for i in record["items"])
                print(f"  {record['text']}\n      -> {read or 'not bought'}")
