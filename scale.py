"""Mark the quantities on a recipe page so the ×2/×3/×4 buttons can swap them.

Every scaled value is worked out here, at build time: each quantity (and any
word that has to become plural with it) is wrapped in a span carrying its text
for each factor. The page script only swaps the text.

What scales:
- Ingredients: the leading amount, any amount with a unit, and numbers in
  parentheses. Sizes ("14.5-oz", "1/2-inch", "8x8") never scale.
- Steps: amounts with a unit and counts of portions. Times, temperatures, pan
  sizes and per-item amounts ("per muffin", "at a time") don't.
- Notes: only the "Serves"/"Makes" bullet.
- Scaled spoon measures roll up into bigger units (4 teaspoons -> "1 tablespoon
  plus 1 teaspoon", 12 tablespoons -> "3/4 cup"). 1x stays as written.
"""
import html
import re
from fractions import Fraction

FACTORS = (1, 2, 3, 4)
# Sizes in teaspoons, for rolling scaled spoon measures up into bigger units.
TSP = {"teaspoon": 1, "tsp": 1, "tablespoon": 3, "tbsp": 3, "cup": 48}
MEASURE = r"(?:teaspoons?|tsp|tablespoons?|tbsp|cups?)\b"

NUMBER = r"(?:\d+ \d+/\d+|\d+/\d+|\d+(?:\.\d+)?)"
UNITS = r"(?:cups?|tablespoons?|teaspoons?|tbsp|tsp|pounds?|ounces?|quarts?|cloves?)"
CONTAINERS = ("can", "bag", "jar", "container", "package", "bunch", "head", "block",
              "slice", "piece", "stalk", "clove", "sprig", "ball")
# A number that isn't part of a size, temperature, time or other word.
AMOUNT = re.compile(
    rf"(?<![\w/.\-])({NUMBER})(?:( to | or )({NUMBER}))?(?![\w/\-]|\.\d)"
)
UNIT_AFTER = re.compile(rf"\s+(?:(?:plus|more)\b|{UNITS}\b)")
STEP_AFTER = re.compile(
    rf"\s+(?:(?:more\s+)?{UNITS}|(?:(?:small|large|thick)\s+)?(?:portions|patties|dollops|mounds|bowls))\b|\s+plus\s+{NUMBER}\s+{UNITS}\b"
)
# "1/4 cup per muffin", "1 tablespoon at a time", a scoop of batter for one fritter.
PER_ITEM = re.compile(
    rf"\s+{UNITS}(?:\s+\w+){{0,2}}?\s+(?:at a time|per |each\)|for mini)|\s+{UNITS} of the batter into"
)


def value(text):
    return sum(Fraction(part) for part in text.split())


def show(number, decimal):
    if decimal:
        return f"{float(number):g}"
    whole, rest = divmod(number.numerator, number.denominator)
    if not rest:
        return str(whole)
    fraction = f"{rest}/{number.denominator}"
    return f"{whole} {fraction}" if whole else fraction


def plural(word):
    lower = word.lower()
    if lower.endswith(("s", "squash", "zucchini")) or lower in ("small", "medium", "large"):
        return word
    if lower.endswith(("ch", "sh", "x")) or lower.endswith("tomato") or lower.endswith("potato"):
        return word + "es"
    if lower.endswith("y") and lower[-2] not in "aeiou":
        return word[:-1] + "ies"
    return word + "s"


def span(values):
    attrs = " ".join(f'data-x{factor}="{html.escape(text)}"' for factor, text in values.items())
    return f'<span class="qty" {attrs}>{html.escape(values[1], quote=False)}</span>'


def word_to_pluralize(text, start, counted):
    """Where the word that agrees with the number ending at `start` is, or None.
    `counted` is False for amounts that have no unit (eggs, onions, cans)."""
    unit = re.compile(rf"\s+(?:more\s+)?({UNITS})\b").match(text, start)
    if unit and unit.group(1) in ("tbsp", "tsp"):
        return None
    if unit:
        return unit.span(1)
    if not counted:
        return None
    phrase = re.compile(r"[^,()]*?(?=,|\(|\)| or | for | plus |\.(?!\d)|$)").match(text, start)
    words = list(re.finditer(r"[^\W\d_]+(?:['’-][^\W\d_]+)*", phrase.group()))
    if not words:
        return None
    named = [w for w in words[:4] if w.group() in CONTAINERS]
    word = named[0] if named else words[-1]
    return start + word.start(), start + word.end()


def friendly(teaspoons, short):
    """A spoon or cup amount in the units you'd measure it with."""
    def part(number, unit):
        if short and unit != "cup":
            unit = {"tablespoon": "tbsp", "teaspoon": "tsp"}[unit]
        elif number > 1:
            unit += "s"
        return f"{show(number, False)} {unit}"

    parts = []
    if teaspoons >= 12:
        # Quarter cups, or thirds when that comes out exact.
        step = 16 if teaspoons % 16 == 0 and teaspoons % 12 else 12
        cups = teaspoons // step
        parts.append(part(Fraction(cups * step, 48), "cup"))
        teaspoons -= cups * step
    if teaspoons >= 3:
        spoons = teaspoons // 3
        if teaspoons - spoons * 3 == Fraction(3, 2):
            spoons += Fraction(1, 2)
        parts.append(part(Fraction(spoons), "tablespoon"))
        teaspoons = max(teaspoons - spoons * 3, 0)
    if teaspoons:
        parts.append(part(Fraction(teaspoons), "teaspoon"))
    return " plus ".join(parts)


def measure_edits(text, kind):
    """Edits that replace a whole spoon measure, including "A plus B" ones."""
    pattern = re.compile(
        rf"(?<![\w/.\-])({NUMBER})(?:\s+({MEASURE}))?"
        rf"(?:\s+plus\s+({NUMBER}))?(?(3)\s+({MEASURE})|(?(2)|(?!)))"
    )
    edits = []
    for match in pattern.finditer(text):
        first, unit, second, unit2 = match.groups()
        start, end = match.span()
        units = [u.rstrip("s") for u in (unit or unit2, unit2) if u]
        if all(u == "cup" for u in units) or re.search(r"(?: to | or )$", text[:start]):
            continue
        if kind == "step" and PER_ITEM.match(text, match.end(1)):
            continue
        total = value(first) * TSP[units[0]]
        if second:
            total += value(second) * TSP[units[1]]
        short = units[-1] in ("tbsp", "tsp")
        edits.append((start, end, {
            f: match.group() if f == 1 else friendly(total * f, short) for f in FACTORS
        }))
    return edits


def mark_text(text, kind):
    """Wrap the quantities in one run of plain text. kind: ingredient, step, yield."""
    edits = measure_edits(text, kind)
    if kind == "ingredient" and text.startswith("Half an "):
        word = re.match(r"Half an (\w+)", text).group(1)
        edits.append((0, 7, {f: "Half an" if f == 1 else show(Fraction(f, 2), False) for f in FACTORS}))
        edits.append((8, 8 + len(word), {f: plural(word) if f > 2 else word for f in FACTORS}))
    for match in AMOUNT.finditer(text):
        first, joiner, second = match.groups()
        start, end = match.span()
        if kind == "ingredient":
            leading = start == 0 or text[:start] in ("Juice of ", "Zest of ")
            in_parens = text.count("(", 0, start) > text.count(")", 0, start)
            if not (leading or in_parens or UNIT_AFTER.match(text, end)
                    or re.match(r"\s+(?:servings|celery|red onion|slices)\b", text[end:])):
                continue
        elif kind == "step":
            juice = text[:start].lower().endswith("juice of ")
            if PER_ITEM.match(text, end) or not (juice or STEP_AFTER.match(text, end)):
                continue
        elif re.match(r"\s+(?:days?|weeks?|months?)\b", text[end:]):
            continue
        last = second or first
        for number_start, number in ((start, first), (match.start(3), second)):
            if number:
                edits.append((number_start, number_start + len(number), {
                    f: number if f == 1 else show(value(number) * f, "." in number) for f in FACTORS
                }))
        word = word_to_pluralize(text, end, kind == "ingredient" or (kind == "step" and juice))
        if word:
            old = text[word[0]:word[1]]
            edits.append((*word, {
                f: plural(old) if f > 1 and value(last) <= 1 and value(last) * f > 1 else old
                for f in FACTORS
            }))
    out, done = [], 0
    for start, end, values in sorted(edits, key=lambda edit: (edit[0], -edit[1])):
        if start < done:
            continue
        out.append(text[done:start])
        out.append(span(values) if len(set(values.values())) > 1 else text[start:end])
        done = end
    out.append(text[done:])
    return "".join(out)


def mark_html(fragment, kind):
    """Apply mark_text to the text of an HTML fragment, leaving tags alone."""
    parts = re.split(r"(<[^>]+>)", fragment)
    return "".join(p if p.startswith("<") else mark_text(p, kind) for p in parts)


def mark_recipe(body):
    """Mark a recipe's rendered HTML, section by section."""
    section, out = "", []
    for part in re.split(r"(<h2>.*?</h2>|<li>.*?</li>|<td class=\"ingredient\".*?</td>)", body, flags=re.DOTALL):
        if part.startswith("<h2>"):
            section = re.sub(r"<[^>]+>", "", part)
        elif part.startswith('<td class="ingredient"'):
            part = mark_html(part, "ingredient")
        elif part.startswith("<li>"):
            inner = part[4:-5]
            if section == "Ingredients":
                part = f"<li>{mark_html(inner, 'ingredient')}</li>"
            elif section == "Steps":
                part = f"<li>{mark_html(inner, 'step')}</li>"
            elif section == "Notes" and re.match(r"(?:<p>)?(?:Serves|Makes)\b", inner):
                part = f"<li>{mark_html(inner, 'yield')}</li>"
        out.append(part)
    return "".join(out)


BAR = """<div class="scale-bar" role="group" aria-label="Recipe quantity" hidden>
""" + "\n".join(
    f'<button type="button" data-factor="{f}" aria-pressed="{str(f == 1).lower()}">{f}×</button>'
    for f in FACTORS
) + """
<p class="scale-note" hidden>Times, temperatures, pan and jar sizes, and most notes are not adjusted.</p>
</div>"""

# The chosen factor is kept in the address (?x=4), so a reload keeps it.
SCRIPT = """<script>
(function () {
  var bar = document.querySelector(".scale-bar");
  var buttons = bar.querySelectorAll("button");
  var params = new URLSearchParams(location.search);
  function scale(factor) {
    document.querySelectorAll(".qty").forEach(function (node) {
      node.textContent = node.getAttribute("data-x" + factor);
    });
    buttons.forEach(function (button) {
      button.setAttribute("aria-pressed", String(button.dataset.factor === factor));
    });
    bar.querySelector(".scale-note").hidden = factor === "1";
  }
  buttons.forEach(function (button) {
    button.addEventListener("click", function () {
      var factor = button.dataset.factor;
      if (factor === "1") params.delete("x");
      else params.set("x", factor);
      var query = params.toString();
      history.replaceState(null, "", query ? "?" + query : location.pathname);
      scale(factor);
    });
  });
  bar.hidden = false;
  var start = params.get("x");
  if (["2", "3", "4"].indexOf(start) >= 0) scale(start);
})();
</script>
"""


def add_scaling(body):
    """The marked-up body with the buttons under the title, plus the page script."""
    return mark_recipe(body).replace("</h1>", "</h1>\n" + BAR, 1), SCRIPT


def report(slugs):
    """Print each line that changes at 4x, to review a recipe's scaled amounts."""
    from pathlib import Path
    from markdown import markdown

    folder = Path(__file__).resolve().parent / "recipes.md"
    for slug in slugs:
        marked = mark_recipe(markdown((folder / f"{slug}.md").read_text(encoding="utf-8")))
        print(f"== {slug}")
        for line in re.findall(r"<li>(.*?)</li>", marked, flags=re.DOTALL):
            at_four = re.sub(r'<span class="qty"[^>]*data-x4="([^"]*)">[^<]*</span>', r"[\1]", line)
            if at_four != line:
                print(" ", html.unescape(re.sub(r"<[^>]+>", "", at_four)))


if __name__ == "__main__":
    import sys

    report(sys.argv[1:])
