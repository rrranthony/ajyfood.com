"""Work out which measuring cups and spoons a recipe needs, at build time.

Reads the leading amount of each ingredient and the amounts in the steps (batter
scoops included), at each quantity from 1/2x to 4x. Amounts in Notes and in
parentheses don't count.

- Pourable things (LIQUIDS) of 1/4 cup or more use the liquid measuring cup.
- Butter is left out: the wrapper is marked.
- The set (the owner's) is 1, 3/4, 2/3, 1/2, 1/3, 1/4 cup; 1 tablespoon; 1, 1/2,
  1/4, 1/8 teaspoon. So 1/2 tablespoon is 1 1/2 teaspoons.

    python3 measure.py [<slug>...]    show each recipe's list at 1/2x, 1x and 4x
"""
import re
from fractions import Fraction as F

from grocery import find_item
from scale import FACTORS, NUMBER, PER_ITEM, TSP, friendly, half_measure, span, value

LIQUIDS = {
    "Water", "Milk", "Oat milk", "Heavy cream", "Half and half", "Kefir",
    "Chicken broth", "Vegetable broth", "Coconut milk", "Orange juice",
    "Red wine", "Lemons", "Limes", "Maple syrup", "Honey", "Agave", "Olive oil", "Neutral oil",
    "Sesame oil", "Soy sauce", "Apple cider vinegar", "Balsamic vinegar", "Red wine vinegar",
    "Rice vinegar", "White vinegar", "White wine vinegar",
}
LIQUID = "liquid measuring cup"
CUPS = [(F(1), "1 cup"), (F(3, 4), "3/4 cup"), (F(2, 3), "2/3 cup"), (F(1, 2), "1/2 cup"), (F(1, 3), "1/3 cup"), (F(1, 4), "1/4 cup")]
SPOONS = [(F(1), "1 teaspoon"), (F(1, 2), "1/2 teaspoon"), (F(1, 4), "1/4 teaspoon"), (F(1, 8), "1/8 teaspoon")]
ORDER = [name for _, name in CUPS] + [LIQUID, "1 tablespoon"] + [name for _, name in SPOONS]

UNIT = r"(cup|tablespoon|teaspoon)s?\b"
# "3 to 4 cups", "1/4 cup plus 3 tablespoons", "1/4 plus 1/8 teaspoon", "1/3-cup", "one teaspoon"
MEASURED = re.compile(
    rf"(?<![\w/.\-])({NUMBER}|one)(?:[ -]{UNIT})?(?:-? (to|or|plus) ({NUMBER})(?:[ -]{UNIT})?)?", re.I)
# Amounts in steps that describe rather than ask for a measure.
DESCRIBES = re.compile(r"(?:roughly|at least) $")
DESCRIBED = re.compile(r"\s+(?:of extra|total)\b")


def split(teaspoons, unit):
    """The cups and spoons for an amount written in `unit`, or None if they can't make it."""
    if unit == "teaspoon":
        sizes, left, tools = SPOONS, teaspoons, set()
    elif unit == "tablespoon":
        whole, rest = divmod(teaspoons, 3)
        more = split(rest, "teaspoon") if rest else set()
        return None if more is None else more | ({"1 tablespoon"} if whole else set())
    else:
        sizes, left, tools = CUPS, teaspoons / 48, set()
        if left % 1 in (F(1, 3), F(2, 3)):
            return ({"1 cup"} if left > 1 else set()) | {"1/3 cup" if left % 1 == F(1, 3) else "2/3 cup"}
    for size, name in sizes:
        if left >= size and not (unit == "cup" and size.denominator == 3):
            tools.add(name)
            left %= size
    return None if left else tools


def tools_for(amount, unit, factor, liquid):
    """The tools for one amount, following what the page shows at that quantity."""
    total = amount * TSP[unit] * factor
    if factor != 1:
        # The page offers a handier unit when it's a single tidy amount; use it.
        handy = friendly(total, False)
        if " plus " not in handy:
            unit = handy.rsplit(" ", 1)[1].rstrip("s")
    if liquid and unit == "cup" and total >= 12:
        return {LIQUID}
    tools = split(total, unit)
    if tools is None:
        hint = half_measure(total, False)
        if hint == "a pinch":
            return set()
        if hint == "a heaping 1/8 teaspoon":
            return {"1/8 teaspoon"}
        tools = set()
        for number, name in re.findall(rf"({NUMBER}) {UNIT}", hint):
            tools |= split(value(number) * TSP[name], name) or set()
    return tools


def amounts(ingredients, steps):
    """(amount, unit, what it measures, whether it scales) for everything measured."""
    found = []

    def read(match, after, scales):
        first, unit, joiner, second, unit2 = match.groups()
        first = "1" if first.lower() == "one" else first
        if not (unit or unit2):
            return
        if unit or joiner:
            found.append((value(first), unit or unit2, after, scales))
        if second and unit2:
            found.append((value(second), unit2, after, scales))

    for line in ingredients:
        line = re.sub(r"\s*\([^)]*\)", "", line)
        match = MEASURED.match(line)
        if match:
            read(match, line[match.end():], True)
    for line in steps:
        for match in MEASURED.finditer(line):
            if DESCRIBES.search(line[:match.start()]) or DESCRIBED.match(line, match.end()):
                continue
            after = " ".join(re.split(r"[,.;()]", line[match.end():])[0].split()[:5])
            scoop = "-" in match.group() or PER_ITEM.match(line, match.end(4) if match[4] else match.end(1))
            read(match, after, not scoop)
    return found


def measuring(ingredients, steps):
    """{factor: [tools, biggest first]}"""
    sets = {factor: set() for factor in FACTORS}
    for amount, unit, what, scales in amounts(ingredients, steps):
        key = find_item(what) or ""
        if key.startswith("Butter,"):
            continue
        for factor in FACTORS:
            sets[factor] |= tools_for(amount, unit, factor if scales else 1, key in LIQUIDS)
    return {factor: sorted(tools, key=ORDER.index) for factor, tools in sets.items()}


def measuring_panel(ingredients, steps):
    """The hidden list behind the "Measuring cups & spoons" button, or "" when nothing is measured."""
    needed = measuring(ingredients, steps)
    if not any(needed.values()):
        return ""
    # Every tool any quantity needs gets a line; it's empty, and hidden, at the others.
    lists = []
    for title, kind in (("Measuring cups", "cup"), ("Measuring spoons", "spoon")):
        lines = [f"<li>{span({f: tool if tool in tools else '' for f, tools in needed.items()})}</li>"
                 for tool in ORDER if kind in tool and any(tool in tools for tools in needed.values())]
        if lines:
            lists.append(f"<div><h3>{title}</h3>\n<ul>\n" + "\n".join(lines) + "\n</ul></div>")
    return '<div class="measures" id="measures" hidden>\n' + "\n".join(lists) + "\n</div>"


if __name__ == "__main__":
    import sys

    from build import ingredient_lines, recipe_sources, step_lines

    for source in recipe_sources():
        if sys.argv[1:] and source.stem not in sys.argv[1:]:
            continue
        text = source.read_text(encoding="utf-8")
        needed = measuring(ingredient_lines(text), step_lines(text))
        print(f"== {source.stem}")
        for factor, label in ((F(1, 2), "1/2x"), (1, "1x"), (4, "4x")):
            print(f"  {label:>4}: {', '.join(needed[factor]) or 'nothing'}")
