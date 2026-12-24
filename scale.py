"""Mark the quantities on a recipe page so the 1/2× to 4× buttons can swap them.

Every scaled value is worked out here, at build time: each quantity (and any
word that has to become plural with it) is wrapped in a span carrying its text
for each factor. The page script only swaps the text.

What scales:
- Ingredients: the leading amount, any amount with a unit, and numbers in
  parentheses. Sizes ("14.5-oz", "1/2-inch", "8x8") never scale.
- Steps: amounts with a unit and counts of portions. Times, temperatures, pan
  sizes and per-item amounts ("per muffin", "at a time") don't.
- Notes: only the "Serves"/"Makes" bullet.
- Scaled amounts keep the recipe's own unit, with the handier one in
  parentheses when it's a tidy single amount: "12 tablespoons (3/4 cup)",
  "32 ounces (2 pounds)". Big amounts gain a quiet hint too (quarts of broth,
  sticks of butter, heads of garlic).
- A pan or jar size named in the Steps becomes "Use four ... pans.".
- At 1/2x, amounts no measuring cup or spoon holds get a hint ("1/8 cup
  (2 tablespoons)"), and so does half an egg.
- 1x always reads exactly as written.
"""
import html
import re
from fractions import Fraction

HALF = Fraction(1, 2)
FACTORS = (HALF, 1, 2, 3, 4)
OTHERS = tuple(f for f in FACTORS if f != 1)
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


def singular(word):
    lower = word.lower()
    if lower.endswith("leaves"):
        return word[:-3] + "f"
    if lower.endswith("ies"):
        return word[:-3] + "y"
    if lower.endswith(("ches", "shes", "xes", "toes")):
        return word[:-2]
    return word[:-1] if lower.endswith("s") and not lower.endswith("ss") else word


def factor_name(factor):
    return f"{float(factor):g}"


def span(values):
    attrs = " ".join(f'data-x{factor_name(factor)}="{html.escape(text)}"' for factor, text in values.items())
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
        portions = re.compile(r"\s+(?:(?:small|large|thick)\s+)?(portions|patties|dollops|mounds|bowls)\b").match(text, start)
        return portions.span(1) if portions else None
    phrase = re.compile(r"(?: boneless,)?[^,()]*?(?=,|\(|\)| or | for | plus |\.(?!\d)|$)").match(text, start)
    words = list(re.finditer(r"[^\W\d_]+(?:['’-][^\W\d_]+)*", phrase.group()))
    if not words:
        return None
    named = [w for w in words[:4] if singular(w.group()) in CONTAINERS]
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


def friendly_range(low, high, short):
    """"3 to 6 teaspoons" -> "1 to 2 tablespoons", only if both ends stay simple."""
    ends = [friendly(low, short), friendly(high, short)]
    if any(" plus " in end for end in ends):
        return None
    (first, unit), (second, unit2) = (end.rsplit(" ", 1) for end in ends)
    if unit.rstrip("s") == unit2.rstrip("s"):
        return f"{first} to {second} {unit2}"
    return None


def range_edits(text, kind):
    pattern = re.compile(rf"(?<![\w/.\-])({NUMBER}) to ({NUMBER})\s+((?:teaspoons?|tsp|tablespoons?|tbsp)\b)")
    edits = []
    for match in pattern.finditer(text):
        low, high, unit = match.groups()
        if kind == "step" and PER_ITEM.match(text, match.end(2)):
            continue
        size, short = TSP[unit.rstrip("s")], unit.rstrip("s") in ("tbsp", "tsp")
        values = {1: match.group()}
        for f in OTHERS:
            original = f"{show(value(low) * f, False)} to {scaled_unit(value(high) * f, unit)}"
            converted = friendly_range(value(low) * f * size, value(high) * f * size, short)
            values[f] = with_hint(original, converted, text, match.start())
        edits.append((*match.span(), values))
    return edits


def pounds(ounces):
    """The pounds equivalent of 16 ounces or more."""
    whole, rest = divmod(ounces, 16)
    if rest % 4 == 0:
        total = ounces / 16
        return f"{show(total, False)} pound{'s' if total > 1 else ''}"
    return f"{whole} pound{'s' if whole > 1 else ''} {show(rest, False)} ounces"


def ounce_edits(text, kind):
    pattern = re.compile(rf"(?<![\w/.\-])({NUMBER}) ounces?\b")
    edits = []
    for match in pattern.finditer(text):
        if re.search(r"(?: to | or )$", text[:match.start()]):
            continue
        if kind == "step" and PER_ITEM.match(text, match.end(1)):
            continue
        amount = value(match.group(1))
        values = {1: match.group()}
        for f in OTHERS:
            total = amount * f
            values[f] = f"{show(total, '.' in match.group(1))} ounce{'s' if total > 1 else ''}"
            if total >= 16 and total.denominator <= 8:
                values[f] = with_hint(values[f], pounds(total), text, match.start())
        edits.append((*match.span(), values))
    return edits


def helpful_extras(text):
    """Small shopping and measuring hints that only appear once scaled up."""
    edits = []

    def add(position, hint):
        values = {f: hint(f) if f > 1 else "" for f in FACTORS}
        if any(values.values()):
            edits.append((position, position, values))

    garlic = re.match(rf"({NUMBER}) cloves garlic", text)
    if garlic:
        cloves = value(garlic.group(1))
        def heads(f):
            count = int(cloves * f / 10 + Fraction(1, 2))
            return f" (about {count} heads)" if cloves * f >= 20 else ""
        add(garlic.end(), heads)

    butter = re.match(rf"({NUMBER}) (cups?|tablespoons?) (?:(?:un)?salted )?butter\b", text)
    if butter:
        size = value(butter.group(1)) * TSP[butter.group(2).rstrip("s")]
        def sticks(f):
            count = size * f / 24
            if count.denominator != 1 or count < 1:
                return ""
            return f" ({count} stick{'s' if count > 1 else ''})"
        add(butter.end(), sticks)

    liquid = re.match(rf"({NUMBER}) cups? (?:[\w-]+ )?(?:broth|water|milk)\b", text)
    if liquid:
        cups = value(liquid.group(1))
        def quarts(f):
            total = cups * f
            if total < 8 or (total / 2).denominator != 1:
                return ""
            return f" ({show(total / 4, False)} quarts)"
        add(liquid.end(), quarts)
    return edits


def scaled_unit(number, unit):
    """The amount in the recipe's own unit: (12, "tablespoon") -> "12 tablespoons"."""
    unit = unit.rstrip("s")
    if number > 1 and unit not in ("tbsp", "tsp"):
        unit += "s"
    return f"{show(number, False)} {unit}"


def half_measure(teaspoons, short):
    """How to measure a halved amount, or None when a normal cup or spoon does it."""
    tiny = {Fraction(1, 16): "a pinch", Fraction(3, 16): "a heaping 1/8 teaspoon",
            Fraction(3, 8): "1/4 plus 1/8 teaspoon"}
    if teaspoons in tiny:
        return tiny[teaspoons].replace("teaspoon", "tsp") if short else tiny[teaspoons]
    return friendly(teaspoons, short)


def half_edits(text, kind):
    """Hints that only appear at 1/2x: odd cup amounts and half eggs."""
    edits = []

    def add(position, hint):
        inside = text.count("(", 0, position) > text.count(")", 0, position)
        hint = f", or {hint}" if inside else f" ({hint})"
        edits.append((position, position, {f: hint if f == HALF else "" for f in FACTORS}))

    for match in re.finditer(rf"(?<![\w/.\-])({NUMBER}) cups?\b(?! plus)", text):
        if re.search(r"(?: to | or | plus )$", text[:match.start()]):
            continue
        if kind == "step" and PER_ITEM.match(text, match.end(1)):
            continue
        cups = value(match.group(1)) / 2
        if (cups * 4).denominator != 1 and (cups * 3).denominator != 1:
            add(match.end(), "6 tablespoons" if cups == Fraction(3, 8) else friendly(cups * 48, False))
    for match in re.finditer(rf"(?<![\w/.\-])({NUMBER}) pounds?\b", text):
        weight = value(match.group(1)) / 2
        if kind == "ingredient" and weight < 1 and (weight * 4).denominator != 1 and "(" not in text[:match.start()]:
            add(match.end(), f"{show(weight * 16, False)} ounces")
    eggs = re.match(r"(\d+) (?:large )?eggs?( whites?)?\b", text)
    if kind == "ingredient" and eggs and int(eggs.group(1)) % 2:
        add(eggs.end(), "half a white is about 1 tablespoon" if eggs.group(2)
            else "half an egg is about 2 tablespoons, beaten")
    return edits


def with_hint(original, converted, text, start, allow_plus=False):
    """Keep the recipe's unit and add the other one, only if it's a tidy single amount."""
    if converted is None or converted == original or (" plus " in converted and not allow_plus):
        return original
    if text.count("(", 0, start) > text.count(")", 0, start):
        return f"{original}, or {converted}"
    return f"{original} ({converted})"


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
        butter = re.match(r"\s+(?:(?:un)?salted )?butter\b", text[end:])
        values = {1: match.group()}
        for f in OTHERS:
            original = scaled_unit(value(first) * f, unit or unit2)
            if second:
                original = (f"{original if unit else show(value(first) * f, False)} plus "
                            f"{scaled_unit(value(second) * f, unit2)}")
            sticks = butter and (total * f / 24).denominator == 1
            converted = half_measure(total * f, short) if f == HALF else friendly(total * f, short)
            values[f] = original if sticks else with_hint(original, converted, text, start, f == HALF and total * f < 3)
        edits.append((start, end, values))
    return edits


def mark_text(text, kind):
    """Wrap the quantities in one run of plain text. kind: ingredient, step, yield."""
    edits = measure_edits(text, kind)
    edits += range_edits(text, kind) + ounce_edits(text, kind) + half_edits(text, kind)
    if kind == "ingredient":
        edits += helpful_extras(text)
    if kind == "ingredient" and text.startswith("Half an "):
        word = re.match(r"Half an (\w+)", text).group(1)
        edits.append((0, 7, {f: "Half an" if f == 1 else show(Fraction(f) / 2, False) for f in FACTORS}))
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
                f: plural(old) if f > 1 and value(last) <= 1 and value(last) * f > 1
                else singular(old) if value(last) > 1 and value(last) * f <= 1 else old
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


PAN = re.compile(r"(\d+x\d+(?:x[\d.]+)?-inch) (?:[\w-]+ )?(pan|dish)\b|(\d/\d-pint|\d-pint) (?:mason )?(jar)\b")
WORDS = {2: "two", 3: "three", 4: "four"}


# A pan with about half the room.
HALF_PANS = {"9x13-inch": "an 8x8-inch pan", "8x8-inch": "a 9x5-inch loaf pan"}


def vessel_note(body):
    """When a recipe names a pan or jar size, say how many the bigger batch needs,
    or which pan suits a half batch."""
    steps = body.partition("<h2>Steps</h2>")[2].partition("<h2>")[0]
    match = PAN.search(re.sub(r"<[^>]+>", "", steps))
    if not match:
        return ""
    size, noun = (match.group(1), match.group(2)) if match.group(1) else (match.group(3), match.group(4))
    plural_noun = "dishes" if noun == "dish" else noun + "s"
    totals = " Amounts in the steps are totals." if noun != "jar" else ""
    values = {f: f"Use {WORDS[f]} {size} {plural_noun}.{totals}" if f > 1 else "" for f in FACTORS}
    if size in HALF_PANS:
        values[HALF] = f"Use {HALF_PANS[size]} and check for doneness early."
    return f'<p class="scale-note">{span(values)}</p>'


def scale_bar(body):
    buttons = "".join(
        f'<button type="button" data-factor="{factor_name(f)}" aria-pressed="{str(f == 1).lower()}">{f}×</button>'
        for f in FACTORS
    )
    return (
        f'<div class="scale-bar" role="group" aria-label="Recipe quantity" hidden>\n'
        f'<div class="scale-buttons">{buttons}</div>\n{vessel_note(body)}\n</div>'
    )


# The chosen factor is kept in the address (?x=4, ?x=0.5), so a reload keeps it.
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
  if (["0.5", "2", "3", "4"].indexOf(start) >= 0) scale(start);
})();
</script>
"""


def add_scaling(body):
    """The marked-up body with the buttons under the title, plus the page script."""
    marked = mark_recipe(body)
    return marked.replace("</h1>", "</h1>\n" + scale_bar(body), 1), SCRIPT


def report(slugs):
    """Print each line that changes at 1/2x and 4x, to review a recipe's scaled amounts."""
    from pathlib import Path
    from markdown import markdown

    folder = Path(__file__).resolve().parent / "recipes.md"
    for slug in slugs:
        marked = mark_recipe(markdown((folder / f"{slug}.md").read_text(encoding="utf-8")))
        for factor in ("0.5", "4"):
            print(f"== {slug} at {factor}x")
            for line in re.findall(r"<li>(.*?)</li>", marked, flags=re.DOTALL):
                scaled = re.sub(
                    rf'<span class="qty"[^>]*data-x{re.escape(factor)}="([^"]*)"[^>]*>[^<]*</span>', r"[\1]", line)
                if scaled != line:
                    print(" ", html.unescape(re.sub(r"<[^>]+>", "", scaled)).replace("[]", ""))


if __name__ == "__main__":
    import sys

    report(sys.argv[1:])
