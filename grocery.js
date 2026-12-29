/* Grocery list (groceries.html) and the ingredient checklists on recipe pages.
   Everything is saved in this browser only; nothing is sent anywhere. */
(function () {
  "use strict";
  var STORE = "ajy-groceries";
  var COLORS = 8;

  /* ---------- saved list ----------
     recipes: [{slug, x: 0.5 or 1-4, color, off: left out for now, skip: [line ids not being bought]}]
     checked: {item: [what it covered when checked]}   edits: {item: "1 bag"}
     extras:  [{name, done}] */
  function load() {
    var saved = null;
    try { saved = JSON.parse(localStorage.getItem(STORE)); } catch (e) { /* storage blocked */ }
    saved = saved || {};
    return {
      recipes: saved.recipes || [], checked: saved.checked || {},
      edits: saved.edits || {}, extras: saved.extras || []
    };
  }
  function save(list) {
    try { localStorage.setItem(STORE, JSON.stringify(list)); return true; } catch (e) { return false; }
  }
  function findRecipe(list, slug) {
    return list.recipes.filter(function (r) { return r.slug === slug; })[0];
  }
  function addRecipe(list, slug) {
    var used = list.recipes.map(function (r) { return r.color; });
    var color = 0;
    while (used.indexOf(color) >= 0) color++;
    var recipe = { slug: slug, x: 1, color: color, off: false, skip: [] };
    list.recipes.push(recipe);
    return recipe;
  }
  function times(x) { return (x === 0.5 ? "1/2" : x) + "×"; }
  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    if (tag === "button") node.type = "button";
    return node;
  }

  if (document.querySelector(".check-tools")) recipePage(document.querySelector(".check-tools"));
  if (document.querySelector(".groceries")) groceryPage();

  /* ---------- recipe page: check off ingredients ---------- */
  function recipePage(tools) {
    var slug = tools.dataset.slug;
    var bar = tools.querySelector(".check-bar");
    var status = bar.querySelector("p");
    var quiet = bar.querySelector(".quiet");
    var main = bar.querySelector(".main");
    var starters = tools.querySelectorAll("[data-mode]");
    var lines = Array.prototype.slice.call(document.querySelectorAll("li[data-line]"));
    var gatherKey = "ajy-gather-" + slug;
    var mode = null;

    function boxes() {
      return lines.map(function (li) { return li.querySelector("input"); }).filter(Boolean);
    }
    function checkedIds() {
      return lines.filter(function (li) {
        var box = li.querySelector("input");
        return box && box.checked;
      }).map(function (li) { return li.dataset.line; });
    }
    function startingIds() {
      if (mode === "gather") {
        try { return JSON.parse(sessionStorage.getItem(gatherKey)) || []; } catch (e) { return []; }
      }
      var recipe = findRecipe(load(), slug);
      return recipe ? recipe.skip.map(function (id) { return id.split("::")[0]; }) : [];
    }
    function update() {
      var total = boxes().length;
      var done = checkedIds().length;
      if (mode === "shop") {
        status.textContent = done ? (total - done) + " to buy" : "Check what you already have";
        main.disabled = done === total;
      } else {
        status.textContent = done === total ? "Everything's out" : (total - done) + " left to get out";
        quiet.hidden = !done;
        try { sessionStorage.setItem(gatherKey, JSON.stringify(checkedIds())); } catch (e) { /* not saved */ }
      }
    }
    function stop() {
      lines.forEach(function (li) {
        var label = li.querySelector("label.check");
        if (!label) return;
        label.querySelector("input").remove();
        var text = label.firstChild;
        while (text.firstChild) li.insertBefore(text.firstChild, label);
        label.remove();
      });
      document.body.classList.remove("checking");
      bar.hidden = true;
      starters.forEach(function (b) { b.setAttribute("aria-pressed", "false"); });
      mode = null;
    }
    function start(next) {
      if (mode) stop();
      mode = next;
      var ids = startingIds();
      lines.forEach(function (li) {
        if (mode === "shop" && li.hasAttribute("data-skip")) return; // water isn't bought
        var label = el("label", "check");
        var box = el("input");
        var text = el("span");
        box.type = "checkbox";
        box.checked = ids.indexOf(li.dataset.line) >= 0;
        while (li.firstChild) text.appendChild(li.firstChild);
        label.appendChild(box);
        label.appendChild(text);
        li.appendChild(label);
        box.addEventListener("change", update);
      });
      document.body.classList.add("checking");
      starters.forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.mode === mode)); });
      quiet.textContent = mode === "shop" ? "Cancel" : "Start over";
      quiet.hidden = false;
      main.disabled = false;
      main.textContent = mode === "gather" ? "Done"
        : findRecipe(load(), slug) ? "Update grocery list" : "Add to grocery list";
      bar.hidden = false;
      update();
    }

    starters.forEach(function (button) {
      button.setAttribute("aria-pressed", "false");
      button.addEventListener("click", function () {
        if (mode === button.dataset.mode) stop();
        else start(button.dataset.mode);
      });
    });
    quiet.addEventListener("click", function () {
      if (mode === "shop") return stop();
      boxes().forEach(function (box) { box.checked = false; });
      update();
    });
    main.addEventListener("click", function () {
      if (mode === "gather") return stop();
      var list = load();
      var recipe = findRecipe(list, slug) || addRecipe(list, slug);
      var factor = Number(new URLSearchParams(location.search).get("x"));
      recipe.x = [0.5, 2, 3, 4].indexOf(factor) >= 0 ? factor : 1;
      recipe.skip = checkedIds();
      recipe.off = false;
      if (save(list)) location.href = "/groceries.html";
      else status.textContent = "This browser is blocking saved lists";
    });
    var measures = document.querySelector(".measures-toggle");
    if (measures) {
      measures.addEventListener("click", function () {
        var panel = document.querySelector(".measures");
        panel.hidden = !panel.hidden;
        measures.setAttribute("aria-expanded", String(!panel.hidden));
      });
      document.querySelector(".measure-tools").hidden = false;
    }
    tools.hidden = false;
  }

  /* ---------- grocery page ---------- */
  function groceryPage() {
    var data = JSON.parse(document.getElementById("grocery-data").textContent);
    var bySlug = {};
    data.recipes.forEach(function (r) { bySlug[r.slug] = r; });
    var root = document.querySelector(".groceries");
    var find = function (selector) { return root.querySelector(selector); };
    var listBox = find(".list");
    var pills = find(".recipe-pills");
    var picker = find(".picker");
    var pickToggle = find(".pick-toggle");
    var clear = find(".clear");
    var list, open = null;

    function reload() {
      list = load();
      list.recipes = list.recipes.filter(function (r) { return bySlug[r.slug]; });
    }

    /* ----- amounts ----- */
    var FRACTIONS = [[0, ""], [1 / 8, "1/8"], [1 / 4, "1/4"], [1 / 3, "1/3"], [3 / 8, "3/8"], [1 / 2, "1/2"],
      [5 / 8, "5/8"], [2 / 3, "2/3"], [3 / 4, "3/4"], [7 / 8, "7/8"], [1, ""]];
    function number(n) {
      var whole = Math.floor(n + 0.001);
      var best = FRACTIONS.reduce(function (a, b) {
        return Math.abs(b[0] - (n - whole)) < Math.abs(a[0] - (n - whole)) ? b : a;
      });
      if (best[0] === 1) whole++;
      return [whole || "", best[1]].filter(Boolean).join(" ") || "0";
    }
    function count(n, word) { return number(n) + " " + (n > 1.001 ? plural(word) : word); }
    function plural(word) {
      if (word === "dozen") return word;
      if (word === "loaf") return "loaves";
      return word + (/(ch|sh|x)$/.test(word) ? "es" : "s");
    }
    function volume(tsp) {
      if (tsp >= 12) return count(tsp / 48, "cup");
      if (tsp >= 3) return count(Math.round(tsp / 1.5) / 2, "tablespoon");
      return count(tsp, "teaspoon");
    }
    function weight(oz) {
      return oz >= 16 ? count(Math.ceil(oz / 4 - 0.01) / 4, "pound") : count(oz, "ounce");
    }
    /* "bag (2 lb)" -> "2 bags (2 lb)" */
    function packages(n, sold) {
      if (!sold) return String(n);
      var parts = sold.match(/^([^(]*?)( \(.*)?$/);
      return n + " " + (n > 1 ? plural(parts[1]) : parts[1]) + (parts[2] || "");
    }

    /* What a recipe needs of an item, in words: "2 1/4 cups, about 1 1/4 pounds". */
    function needText(key, item, sums, packs) {
      var out = packs.map(function (p) { return packages(p.n, p.label); });
      var citrus = key === "Lemons" || key === "Limes";
      Object.keys(sums).forEach(function (unit) {
        var q = sums[unit];
        if (!q || unit === "zest") return;
        if (unit === "tsp") {
          var text = volume(q) + (citrus ? " juice" : "");
          if (/^Butter/.test(key) && q >= 12) text += " (" + count(q / 24, "stick") + ")";
          else if (q >= 48 && item.holds.oz && item.holds.tsp && / (oz|lb)\)$/.test(item.sold)) {
            var oz = q * item.holds.oz / item.holds.tsp;
            text += ", about " + (oz >= 16 ? weight(oz) : count(Math.round(oz), "ounce"));
          }
          out.push(text);
        } else if (unit === "oz") out.push(weight(q));
        else if (unit === "each") out.push(number(q));
        else out.push(count(q, unit));
      });
      return out.join(" + ");
    }

    /* What to put in the cart, rounded up to whole packages. */
    function buyText(item, sums, packs, need) {
      var holds = item.holds;
      var units = 0, known = true, loose = false;
      if (item.sold === "weight") {
        var oz = 0;
        Object.keys(sums).forEach(function (u) {
          if (u === "some" || !sums[u]) return;
          if (u === "oz") oz += sums[u];
          else if (holds[u] && holds.oz) oz += sums[u] * holds.oz / holds[u];
          else known = false;
        });
        return known && oz ? weight(oz) : need || "some";
      }
      Object.keys(sums).forEach(function (u) {
        if (u === "zest") return;
        loose = true;
        if (u === "some") return;
        if (holds[u]) units += sums[u] / holds[u];
        else if (u === "each" || u === item.sold.split(" ")[0]) units += sums[u];
        else known = false;
      });
      if (!known) return need;
      if (sums.zest) { units = Math.max(units, sums.zest); loose = true; }
      var groups = packs.map(function (p) { return { n: p.n, size: p.size, label: p.label }; });
      if (loose) {
        var n = Math.max(1, Math.ceil(units - 0.02));
        var size = Number((item.sold.match(/\(([\d.]+) oz\)/) || [])[1]) || null;
        var same = groups.filter(function (g) { return size && g.size && Math.abs(g.size - size) <= 1.5; })[0];
        if (same) same.n += n;
        else groups.push({ n: n, label: item.sold });
      }
      return groups.map(function (g) { return packages(Math.ceil(g.n - 0.02), g.label); }).join(" + ");
    }

    /* Add everything up. Returns {rows: to buy, skipped: not being bought}. */
    function totals() {
      var rows = {}, skipped = {};
      list.recipes.forEach(function (chosen) {
        if (chosen.off) return;
        bySlug[chosen.slug].lines.forEach(function (line) {
          line.items.forEach(function (part) {
            var skip = chosen.skip.indexOf(line.id) >= 0 || chosen.skip.indexOf(line.id + "::" + part.key) >= 0;
            var into = skip ? skipped : rows;
            var row = into[part.key] = into[part.key] || { key: part.key, uses: [] };
            row.uses.push({ recipe: chosen, line: line, part: part });
          });
        });
      });
      var all = Object.keys(rows).map(function (key) { return rows[key]; });
      all.forEach(function (row) {
        var item = data.items[row.key] || { section: data.sections.length, sold: "", holds: {} };
        var sums = {}, packs = [];
        row.uses.forEach(function (use) {
          var q = use.part.q * use.recipe.x;
          if (use.part.u !== "pack") {
            sums[use.part.u] = (sums[use.part.u] || 0) + q;
            return;
          }
          /* 14-, 14.5- and 15-oz cans are the same can at the store. */
          var size = use.part.size || null;
          var word = item.sold.split(" (")[0] || "package";
          var same = packs.filter(function (p) {
            return p.size === size || (p.size && size && size > 10 && Math.abs(p.size - size) <= 1.5);
          })[0];
          if (same) same.n += q;
          else packs.push({ n: q, size: size, label: size ? word + " (" + size + " oz)" : item.sold });
        });
        row.section = item.section;
        row.need = needText(row.key, item, sums, packs);
        row.suggested = buyText(item, sums, packs, row.need);
        if (row.need === row.suggested) row.need = "";
        row.optional = row.uses.every(function (use) { return use.line.optional; });
        row.covers = row.uses.map(function (use) {
          return use.recipe.slug + "*" + use.recipe.x + ":" + use.line.id;
        });
      });
      return { rows: all, skipped: Object.keys(skipped).map(function (key) { return skipped[key]; }) };
    }
    /* Checked, unless a recipe added since then needs more of it. */
    function isChecked(row) {
      var before = list.checked[row.key];
      return !!before && row.covers.every(function (c) { return before.indexOf(c) >= 0; });
    }

    /* ----- drawing ----- */
    function pill(recipe, tag) {
      var node = el(tag, "pill c" + (recipe.color % COLORS), bySlug[recipe.slug].title);
      if (recipe.x !== 1) node.appendChild(el("b", "", " " + times(recipe.x)));
      return node;
    }
    function drawPills() {
      pills.textContent = "";
      list.recipes.forEach(function (recipe) {
        var node = pill(recipe, "button");
        node.setAttribute("aria-pressed", String(!recipe.off));
        node.addEventListener("click", function () {
          recipe.off = !recipe.off;
          node.setAttribute("aria-pressed", String(!recipe.off));
          save(list);
          drawList();
        });
        pills.appendChild(node);
      });
      find(".pill-hint").hidden = list.recipes.length < 2;
      pickToggle.textContent = picker.hidden ? (list.recipes.length ? "Change recipes" : "Choose recipes") : "Done choosing";
      pickToggle.setAttribute("aria-expanded", String(!picker.hidden));
    }
    function drawRow(row) {
      var li = el("li", "row");
      var label = el("label");
      var box = el("input");
      box.type = "checkbox";
      box.checked = isChecked(row);
      li.classList.toggle("done", box.checked);
      box.addEventListener("change", function () {
        if (box.checked) list.checked[row.key] = row.covers;
        else delete list.checked[row.key];
        li.classList.toggle("done", box.checked);
        save(list);
      });
      var text = el("span", "what");
      text.appendChild(el("span", "name", row.key + (row.optional ? " (optional)" : "")));
      if (row.need) text.appendChild(el("span", "need", "need " + row.need));
      if (list.recipes.length > 1) {
        var from = el("span", "from"), seen = [];
        row.uses.forEach(function (use) {
          if (seen.indexOf(use.recipe) >= 0) return;
          seen.push(use.recipe);
          from.appendChild(pill(use.recipe, "span"));
        });
        text.appendChild(from);
      }
      label.appendChild(box);
      label.appendChild(text);
      li.appendChild(label);

      var amount = el("button", "amount", list.edits[row.key] || row.suggested);
      amount.setAttribute("aria-label", "Change " + row.key + ", " + amount.textContent);
      amount.setAttribute("aria-expanded", String(open === row.key));
      amount.addEventListener("click", function () {
        open = open === row.key ? null : row.key;
        drawList();
        focusAmount(row.key);
      });
      amount.dataset.key = row.key;
      li.appendChild(amount);
      if (open === row.key) li.appendChild(drawEditor(row, amount));
      return li;
    }
    function drawEditor(row, amount) {
      var box = el("div", "editor");
      var label = el("label", "", "Buy ");
      var input = el("input");
      input.type = "text";
      input.value = list.edits[row.key] || row.suggested;
      input.autocomplete = "off";
      function commit() {
        var typed = input.value.trim();
        if (typed && typed !== row.suggested) list.edits[row.key] = typed;
        else delete list.edits[row.key];
        amount.textContent = typed || row.suggested;
        save(list);
      }
      input.addEventListener("input", commit);
      input.addEventListener("keydown", function (event) {
        if (event.key !== "Enter" && event.key !== "Escape") return;
        event.preventDefault(); /* or Enter also presses the button that gets focus */
        open = null;
        drawList();
        focusAmount(row.key);
      });
      label.appendChild(input);
      box.appendChild(label);
      var uses = el("ul");
      row.uses.forEach(function (use) {
        var line = el("li", "", use.line.text + (use.recipe.x !== 1 ? " (" + times(use.recipe.x) + ")" : ""));
        uses.appendChild(line);
      });
      box.appendChild(uses);
      var remove = el("button", "quiet", "Don't need it");
      remove.addEventListener("click", function () {
        row.uses.forEach(function (use) { use.recipe.skip.push(use.line.id + "::" + row.key); });
        open = null;
        save(list);
        drawList();
      });
      box.appendChild(remove);
      if (list.edits[row.key]) {
        var reset = el("button", "quiet", "Back to " + row.suggested);
        reset.addEventListener("click", function () {
          delete list.edits[row.key];
          save(list);
          drawList();
          focusAmount(row.key);
        });
        box.appendChild(reset);
      }
      return box;
    }
    function focusAmount(key) {
      listBox.querySelectorAll(".amount").forEach(function (node) {
        if (node.dataset.key === key) node.focus();
      });
    }
    function drawExtra(extra) {
      var li = el("li", "row"), label = el("label"), box = el("input");
      box.type = "checkbox";
      box.checked = !!extra.done;
      li.classList.toggle("done", box.checked);
      box.addEventListener("change", function () {
        extra.done = box.checked;
        li.classList.toggle("done", box.checked);
        save(list);
      });
      label.appendChild(box);
      var text = el("span", "what");
      text.appendChild(el("span", "name", extra.name));
      label.appendChild(text);
      li.appendChild(label);
      var remove = el("button", "amount", "Remove");
      remove.setAttribute("aria-label", "Remove " + extra.name);
      remove.addEventListener("click", function () {
        list.extras.splice(list.extras.indexOf(extra), 1);
        save(list);
        drawList();
      });
      li.appendChild(remove);
      return li;
    }
    /* Something typed in goes to its section when its name is one the site knows. */
    function sectionOf(name) {
      var wanted = name.toLowerCase();
      var key = Object.keys(data.items).filter(function (k) {
        var known = k.toLowerCase();
        return known === wanted || known === wanted + "s" || known.split(",")[0] === wanted;
      })[0];
      return key ? data.items[key].section : data.sections.length;
    }
    function drawList() {
      var now = totals();
      listBox.textContent = "";
      data.sections.concat("Everything else").forEach(function (title, index) {
        var rows = now.rows.filter(function (r) { return r.section === index; })
          .sort(function (a, b) { return a.key.localeCompare(b.key); });
        var extras = list.extras.filter(function (e) { return sectionOf(e.name) === index; });
        if (!rows.length && !extras.length) return;
        listBox.appendChild(el("h2", "", title));
        var ul = el("ul");
        rows.forEach(function (row) { ul.appendChild(drawRow(row)); });
        extras.forEach(function (extra) { ul.appendChild(drawExtra(extra)); });
        listBox.appendChild(ul);
      });
      if (!listBox.firstChild && picker.hidden) {
        listBox.appendChild(el("p", "empty", list.recipes.length ? "Nothing to buy." : "Choose recipes to start a list."));
      }

      var skipped = find(".skipped");
      skipped.hidden = !now.skipped.length;
      skipped.querySelector("summary").textContent = "Not buying (" + now.skipped.length + ")";
      var ul = skipped.querySelector("ul");
      ul.textContent = "";
      now.skipped.forEach(function (row) {
        var li = el("li", "", row.key + " ");
        var back = el("button", "quiet", "Add back");
        back.setAttribute("aria-label", "Add back " + row.key);
        back.addEventListener("click", function () {
          row.uses.forEach(function (use) {
            use.recipe.skip = use.recipe.skip.filter(function (id) {
              return id !== use.line.id && id !== use.line.id + "::" + row.key;
            });
          });
          save(list);
          drawList();
        });
        li.appendChild(back);
        ul.appendChild(li);
      });
      find(".list-actions").hidden = !list.recipes.length && !list.extras.length;
      clear.textContent = "Clear list";
    }

    /* ----- choosing recipes ----- */
    function drawPicker() {
      var wanted = find(".picker input").value.trim().toLowerCase();
      var ul = picker.querySelector("ul");
      ul.textContent = "";
      data.recipes.forEach(function (r) {
        if (wanted && r.title.toLowerCase().indexOf(wanted) < 0) return;
        var chosen = findRecipe(list, r.slug);
        var li = el("li"), label = el("label"), box = el("input");
        box.type = "checkbox";
        box.checked = !!chosen;
        label.appendChild(box);
        label.appendChild(el("span", "", r.title));
        li.appendChild(label);
        var amount = el("select");
        amount.setAttribute("aria-label", "Quantity of " + r.title);
        [0.5, 1, 2, 3, 4].forEach(function (x) { amount.appendChild(new Option(times(x), x)); });
        amount.value = chosen ? chosen.x : 1;
        amount.hidden = !chosen;
        li.appendChild(amount);
        box.addEventListener("change", function () {
          if (box.checked) chosen = addRecipe(list, r.slug);
          else list.recipes.splice(list.recipes.indexOf(chosen), 1);
          amount.hidden = !box.checked;
          amount.value = 1;
          changed();
        });
        amount.addEventListener("change", function () {
          chosen.x = Number(amount.value);
          changed();
        });
        ul.appendChild(li);
      });
      if (!ul.firstChild) ul.appendChild(el("li", "empty", "No recipe by that name."));
    }
    function changed() {
      save(list);
      drawPills();
      drawList();
    }
    find(".picker input").addEventListener("input", drawPicker);
    pickToggle.addEventListener("click", function () {
      picker.hidden = !picker.hidden;
      if (!picker.hidden) {
        find(".picker input").value = "";
        drawPicker();
      }
      drawPills();
      drawList();
    });

    find(".add-item").addEventListener("submit", function (event) {
      event.preventDefault();
      var input = event.target.querySelector("input");
      var name = input.value.trim();
      if (!name) return;
      list.extras.push({ name: name.charAt(0).toUpperCase() + name.slice(1), done: false });
      input.value = "";
      save(list);
      drawList();
    });
    clear.addEventListener("click", function () {
      if (clear.textContent === "Clear list") {
        clear.textContent = "Tap again to clear everything";
        return;
      }
      list.recipes = [];
      list.extras = [];
      list.checked = {};
      list.edits = {};
      open = null;
      if (!picker.hidden) drawPicker();
      changed();
    });

    function drawAll() {
      reload();
      drawPills();
      if (!picker.hidden) drawPicker();
      drawList();
    }
    /* Coming back with the back button, or a change in another tab. */
    window.addEventListener("pageshow", function (event) { if (event.persisted) drawAll(); });
    window.addEventListener("storage", function (event) { if (event.key === STORE) drawAll(); });
    drawAll();
  }
})();
