#!/usr/bin/env python3
"""Check, build and test a study workbook from a plan.json.

  study_plan.py check plan.json
  study_plan.py build plan.json out.xlsx [--keep old.xlsx] [--from YYYY-MM-DD]
  study_plan.py test  plan.json out.xlsx

The plan format is in references/plan-format.md. Needs Python 3.9+ and openpyxl.
`test` (and the cached values that phone previews show) also need LibreOffice.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse
from xml.sax.saxutils import escape

DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
DAY_PT = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]
REVIEW, RECOVERY = "Revisão", "Recuperação"
KIND_PT = {"off": "Livre", "replace": "Troca o dia", "note": ""}
LATE_ROWS, DATE_ROWS, SPECIAL_ROWS = 6, 30, 8


# ---------------------------------------------------------------- plan model

def d(s):
    return date.fromisoformat(s) if s else None


def load(path):
    p = json.loads(Path(path).read_text(encoding="utf-8"))
    p.setdefault("block_minutes", 60)
    m = p["block_minutes"]
    p.setdefault("split", [round(m * 5 / 12), round(m * 5 / 12), m - 2 * round(m * 5 / 12)])
    p.setdefault("min_score", 7)
    p.setdefault("deadline", None)
    p.setdefault("review_days", [1, 7, 30] if p["deadline"] else [1, 7, 21, 60])
    p.setdefault("final_days", 7)
    for k in ("special_blocks", "dates", "deliverables", "short_day", "notes"):
        p.setdefault(k, [])
    p.setdefault("exam", None)
    p.setdefault("warmup_minutes", 0)
    p.setdefault("recovery_extra", "reserve")
    p.setdefault("practice_kind", "recall")
    for s in p["subjects"]:
        s.setdefault("slot", s["name"])
    return p


def blocks_of(p):
    """One dict per block, main ones first and Reserve ones last inside each subject."""
    out, tid = [], 0
    for s in p["subjects"]:
        topics = sorted(s["topics"], key=lambda t: t.get("reserve") or 0)
        for t in topics:
            tid += 1
            n = len(t["parts"])
            for i, part in enumerate(t["parts"], 1):
                label = t["name"]
                if n > 1:
                    label += f", parte {i} de {n}" + (f": {part['name']}" if part.get("name") else "")
                out.append(dict(subject=s["name"], slot=s["slot"], topic=t["name"], tid=tid, n=n, i=i, label=label,
                                reserve=t.get("reserve"), review=t.get("review"), part=part))
    return out


def reviews_a_day(p):
    """How many topics fit in the day's review: 6 in a Revisão slot, one per 5 min of warm-up."""
    return max(1, p["warmup_minutes"] // 5) if p["warmup_minutes"] else 6


def review_load(p, blocks):
    """Walk the plan as a student who keeps up. Returns (longest list on a study day, left at the end)."""
    if not p["deadline"]:
        return 0, 0
    end, final = d(p["deadline"]), d(p["deadline"]) - timedelta(days=p["final_days"])
    done, due, longest = {}, {}, 0
    for b in blocks:
        if not b["reserve"]:
            done[b["tid"]] = max(done.get(b["tid"], b["planned"]), b["planned"])
    count = Counter()

    def following(t, last):
        k = count[t]
        if k < len(p["review_days"]):
            nxt = last + timedelta(days=p["review_days"][k])
            if k == 0 or nxt < final:
                return nxt if nxt < end else None
        if last < final:
            return min(end - timedelta(days=1), max(final + timedelta(days=t % max(1, p["final_days"] - 2)),
                                                    last + timedelta(days=1)))
        return None
    for day, slots in study_days(p, d(p["start"]), end - timedelta(days=1)):
        if p["warmup_minutes"] or REVIEW in slots:
            today = sorted((x, t) for t, x in due.items() if x and x <= day)
            longest = max(longest, len(today))
            for _, t in today[:reviews_a_day(p)]:
                count[t] += 1
                due[t] = following(t, day)
        for t, x in done.items():
            if x == day:
                due[t] = following(t, day)
    return longest, sum(1 for x in due.values() if x and x < end)


def study_days(p, start, end):
    """(date, subject slots) for every day that follows the weekly grid."""
    skip = {d(x["date"]) for x in p["dates"] if x.get("kind") in ("off", "replace")}
    day = start
    while day <= end:
        slots = p["week"].get(DAYS[day.weekday()], [])
        if slots and day not in skip:
            yield day, slots
        day += timedelta(days=1)


def schedule(p, blocks, start=None):
    """Set b['planned'] by walking the weekly grid; return blocks that found no slot."""
    start = max(d(p["start"]), start or d(p["start"]))
    end = d(p["deadline"]) - timedelta(days=1) if p["deadline"] else start + timedelta(days=1100)
    queue = defaultdict(list)
    for b in blocks:
        b["planned"] = b.get("done")
        if not b["reserve"] and not b.get("done"):
            queue[b["slot"]].append(b)
    slots_seen = Counter()
    for day, slots in study_days(p, start, end):
        for s in slots:
            slots_seen[s] += 1
            if queue[s]:
                queue[s].pop(0)["planned"] = day
        if not p["deadline"] and not any(queue.values()):
            break
    return [b for q in queue.values() for b in q], slots_seen


# --------------------------------------------------------------------- check

def check(p):
    err, warn = [], []
    names = [s["name"] for s in p["subjects"]]
    slot_names = {s["slot"] for s in p["subjects"]}
    specials = {x["name"] for x in p["special_blocks"]}
    used = {s for day in p["week"].values() for s in day}
    for k in p["week"]:
        if k not in DAYS:
            err.append(f"week: '{k}' is not one of {', '.join(DAYS)}")
    for s in sorted(used - slot_names - specials - {REVIEW, RECOVERY}):
        err.append(f"week: '{s}' is neither a subject nor a special block")
    for s in p["subjects"]:
        if s["slot"] not in used:
            err.append(f"week: subject '{s['name']}' has no slot in the week")
    if len(set(names)) != len(names):
        err.append("subjects: repeated name")
    if REVIEW not in used and not p["warmup_minutes"]:
        err.append(f"week: no '{REVIEW}' slot and no warmup_minutes, so spaced reviews never happen")
    if RECOVERY not in used:
        warn.append(f"week: no '{RECOVERY}' slot, so one missed day leaves the rest of the plan late")
    if p["recovery_extra"] not in ("reserve", "ahead"):
        err.append("recovery_extra: must be reserve or ahead")
    if p["practice_kind"] not in ("recall", "doing"):
        err.append("practice_kind: must be recall or doing")
    if len(p["review_days"]) > (3 if p["deadline"] else 4):
        err.append("review_days: at most 3 with a deadline (the 4th review is the final stretch), 4 without")
    if sum(p["split"]) != p["block_minutes"] or len(p["split"]) != 3:
        err.append("split: needs three numbers that add up to block_minutes")
    if len(p["special_blocks"]) > SPECIAL_ROWS:
        err.append(f"special_blocks: at most {SPECIAL_ROWS}")
    if len(p["dates"]) + len(p["deliverables"]) + 1 > DATE_ROWS:
        err.append(f"dates: at most {DATE_ROWS - 1}, deliverables included")
    if not p["exam"] and not p["deliverables"]:
        err.append("no exam and no deliverables: nothing shows whether the goal was reached")
    for x in p["dates"]:
        if x.get("kind", "note") not in KIND_PT:
            err.append(f"dates: kind '{x['kind']}' must be off, replace or note")
    for x in p["deliverables"]:
        if not x.get("done_when"):
            err.append(f"deliverable '{x['name']}': missing done_when")

    blocks, places, urls, doubts = blocks_of(p), defaultdict(set), defaultdict(set), []
    seen = Counter((b["subject"], b["label"]) for b in blocks)
    err += [f"'{k[1]}': repeated topic in {k[0]}" for k, n in seen.items() if n > 1]
    for b in blocks:
        part, at = b["part"], f"[{b['subject']}] {b['label']}"
        if len(part.get("do", "")) > 240:
            warn.append(f"{at}: 'do' has {len(part['do'])} characters and gets cut in Hoje; keep it under 240")
        if len(part.get("do", "")) < 25:
            err.append(f"{at}: 'do' must say what to do in this block")
        if not part.get("practice"):
            err.append(f"{at}: no practice")
        if not part.get("video") and not part.get("reading") and not part.get("only_practice"):
            err.append(f"{at}: nothing to learn from (video or reading), and not marked only_practice")
        minutes = 0
        for kind in ("video", "reading", "practice"):
            m = part.get(kind)
            if not m:
                continue
            if not m.get("title"):
                err.append(f"{at}: {kind} has no title")
            if kind != "practice":
                minutes += m.get("minutes") or 0
                if not m.get("minutes"):
                    err.append(f"{at}: {kind} has no minutes (of the stretch to use, not of the whole)")
            if not m.get("where"):
                err.append(f"{at}: {kind} does not say where (pages, section, from minute to minute, questions)")
            if m.get("url"):
                u = urlparse(m["url"])
                if u.scheme not in ("http", "https") or not u.netloc:
                    err.append(f"{at}: {kind} has a broken address")
                elif u.path in ("", "/") and not u.query:
                    err.append(f"{at}: {kind} points to a home page, not to the material")
                if not m.get("checked"):
                    err.append(f"{at}: {kind} was not opened (no 'checked' date)")
                places[(m["url"], m.get("where", ""))].add(b["tid"])
                urls[m["url"]].add(b["tid"])
                if m.get("unverified"):
                    doubts.append(f"{at}: {kind}, {m['unverified']}")
            elif not m.get("no_url"):
                err.append(f"{at}: {kind} has no url; if it is a book, a class or an own exercise, "
                           "say how to find it in 'no_url'")
        if minutes > p["block_minutes"] - p["split"][2] - 5:
            err.append(f"{at}: {minutes} min of material leaves no time to practise in "
                       f"{p['block_minutes']} min; split it into parts")
        elif minutes > p["split"][0] * 1.3:
            warn.append(f"{at}: {minutes} min of material for {p['split'][0]} min of learning")
    for (u, w), t in places.items():
        if len(t) > 1:
            err.append(f"same link and same place in {len(t)} topics: {u} ({w})")
    for u, t in urls.items():
        if len(t) > max(3, len({b['tid'] for b in blocks}) * 0.3):
            warn.append(f"{len(t)} topics lean on one address: {u}")
    order = [t["reserve"] for s in p["subjects"] for t in s["topics"] if t.get("reserve")]
    if sorted(order) != list(range(1, len(order) + 1)):
        err.append("reserve: number the Reserve topics 1, 2, 3... in order of entry, with no repeats")

    if doubts:
        warn.append(f"{len(doubts)} link(s) marked unverified; tell the user. First: {doubts[0]}")
    left, slots = schedule(p, blocks)
    per_slot = Counter(b["slot"] for b in blocks if not b["reserve"])
    slot_of = {s["name"]: s["slot"] for s in p["subjects"]}
    print(f"{'Subject':<34}{'blocks':>8}{'slots':>8}{'reserve':>9}")
    shared = set()
    for s in names:
        need = sum(b["subject"] == s and not b["reserve"] for b in blocks)
        res = sum(b["subject"] == s and bool(b["reserve"]) for b in blocks)
        print(f"{s[:33]:<34}{need:>8}{'same' if slot_of[s] in shared else slots[slot_of[s]] if p['deadline'] else '-':>8}{res:>9}")
        shared.add(slot_of[s])
    for s in [REVIEW, RECOVERY] + sorted(specials):
        if s in used and p["deadline"]:
            print(f"{s[:33]:<34}{'':>8}{slots[s]:>8}")
    if p["deadline"] and not left:
        for s in names:
            free = slots[slot_of[s]] - per_slot[slot_of[s]]
            small = min((len(t["parts"]) for x in p["subjects"] if x["name"] == s for t in x["topics"]
                         if t.get("reserve")), default=0)
            if small and free - small >= 0.2 * slots[slot_of[s]]:
                warn.append(f"{s}: {free} free slots and topics in the Reserve; move some into the main plan")
    if left:
        for s, n in Counter(b["slot"] for b in left).items():
            err.append(f"{s}: {n} block(s) do not fit before the deadline; give it more slots, "
                       "trim it or move topics to the Reserve")
    else:
        last = max(b["planned"] for b in blocks if b["planned"])
        print(f"Main plan ends on {last:%d/%m/%Y}")
        if p["deadline"]:
            if (d(p["deadline"]) - last).days < 4:
                warn.append("the last new topic is less than 4 days before the deadline: no time to review it well")
            longest, over = review_load(p, blocks)
            print(f"Reviews: at most {longest} on the list in one day, {over} left at the end "
                  f"(room for {reviews_a_day(p)} a day)")
            if over > 2:
                warn.append(f"{over} reviews do not fit before the deadline; raise final_days, "
                            "use fewer review_days or give reviews more time")
    for x in warn:
        print("WARNING", x)
    for x in err:
        print("ERROR", x)
    print(f"{len(err)} error(s), {len(warn)} warning(s)")
    return not err


# --------------------------------------------------------------------- build

COLS = ["Assunto", "Feito em", "Nota de 0 a 10", "Situação", "Previsto", "O que fazer neste bloco",
        "Vídeo", "Leitura", "Prática", "Revisão 1", "Revisão 2", "Revisão 3", "Revisão 4",
        "Próxima revisão", "Anotações",
        "Matéria", "Nome completo", "Ordem na Reserva", "Concluído em", "Na fila", "Fila", "Posição",
        "Recuperação", "Revisar", "Atraso", "Link vídeo", "Link leitura", "Link prática",
        "Nome vídeo", "Nome leitura", "Nome prática", "Espaço", "Como rever"]


def material(m):
    if not m:
        return "", ""
    text = m["title"] + (f", {m['where']}" if m.get("where") else "")
    if not m.get("url"):
        text += f" ({m['no_url']})" if m.get("no_url") else ""
    return m.get("url") or "", text


def read_old(path):
    """What the student typed in an existing workbook, by (subject, topic)."""
    from openpyxl import load_workbook
    wb = load_workbook(path)
    val = load_workbook(path, data_only=True)
    ws, vs = wb["Assuntos"], val["Assuntos"]
    head = {c.value: c.column for c in ws[1] if c.value}
    typed = ["Feito em", "Nota de 0 a 10", "Revisão 1", "Revisão 2", "Revisão 3", "Revisão 4", "Anotações"]
    rows = {}
    for r in range(2, ws.max_row + 1):
        key = (vs.cell(r, head["Matéria"]).value, vs.cell(r, head["Nome completo"]).value)
        if key[1]:
            v = {k: ws.cell(r, head[k]).value for k in typed}
            v = {k: x for k, x in v.items() if x not in (None, "") and not str(x).startswith("=")}
            if v:
                rows[key] = v
    tabs = {}
    for name in ("Erros", "Simulados", "Entregas"):
        if name in wb.sheetnames:
            tabs[name] = [[c.value for c in row] for row in wb[name].iter_rows(min_row=2)]
    return rows, tabs


def build(p, out, keep=None, start=None):
    from openpyxl import Workbook
    from openpyxl.formatting.rule import FormulaRule
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter as L
    from openpyxl.worksheet.datavalidation import DataValidation

    blocks = blocks_of(p)
    old, old_tabs = read_old(keep) if keep else ({}, {})
    lost = dict(old)
    for b in blocks:
        b["typed"] = lost.pop((b["subject"], b["label"]), {})
        done = b["typed"].get("Feito em")
        b["done"] = done.date() if isinstance(done, datetime) else done
    left, _ = schedule(p, blocks, start)
    if left:
        sys.exit(f"{len(left)} block(s) do not fit; run check")

    F = "Arial"
    INK, SOFT, TEAL, PALE, YEL, LINE = "1F2933", "6B7280", "1E7063", "E8F3F0", "FFF6D6", "D9DEE3"
    fill = lambda c: PatternFill("solid", fgColor=c)
    font = lambda **k: Font(**{"name": F, "size": 10, "color": INK, **k})
    under = Border(bottom=Side(style="thin", color=LINE))
    wrap = Alignment(wrap_text=True, vertical="center")
    flat = Alignment(vertical="center")
    mid = Alignment(horizontal="center", vertical="center", wrap_text=True)
    DATE = "dd/mm/yyyy"
    wb = Workbook()
    hj = wb.active
    hj.title = "Hoje"
    cu, a, er = wb.create_sheet("Como usar"), wb.create_sheet("Assuntos"), wb.create_sheet("Erros")
    av = wb.create_sheet("Simulados" if p["exam"] else "Entregas")
    aj = wb.create_sheet("Ajustes")
    for ws, c in ((hj, TEAL), (cu, "7259A5"), (a, "3A82C4"), (er, "BF5649"), (av, "D8A31C"), (aj, "898F91")):
        ws.sheet_view.showGridLines = False
        ws.sheet_properties.tabColor = c

    def put(ws, ref, v, f=None, fl=None, al=wrap, nf=None, bd=None):
        c = ws[ref]
        c.value, c.font, c.alignment = v, f or font(), al
        if fl:
            c.fill = fill(fl)
        if nf:
            c.number_format = nf
        if bd:
            c.border = bd
        return c

    def header(ws, row, names, color=TEAL):
        for i, n in enumerate(names, 1):
            put(ws, f"{L(i)}{row}", n, font(bold=True, color="FFFFFF"), color, mid)
        ws.row_dimensions[row].height = 30

    def lines(text, width):
        return sum(max(1, -(-len(x) // max(1, int(width)))) for x in str(text or "").split("\n"))

    # ---- Ajustes
    width = max(len(v) for v in p["week"].values())
    put(aj, "A1", "Ajustes", font(bold=True, size=14))
    put(aj, "A2", "Mude só as células amarelas. Se a data final ou a semana mudar muito, peça ao Claude "
                  "para refazer a coluna Previsto: ela não se recalcula sozinha.", font(color=SOFT))
    aj.merge_cells("A2:H2")
    aj.row_dimensions[2].height = 30
    days = list(p["review_days"]) + [None] * (4 - len(p["review_days"]))
    setup = [("Primeiro dia de estudo", d(p["start"]), DATE), ("Data final", d(p["deadline"]), DATE),
             ("1ª revisão, dias depois", days[0], "0"), ("2ª revisão, dias depois da 1ª", days[1], "0"),
             ("3ª revisão, dias depois da 2ª", days[2], "0"), ("4ª revisão, dias depois da 3ª", days[3], "0"),
             ("Nota mínima", p["min_score"], "0"),
             ("Reta final, em dias", p["final_days"] if p["deadline"] else None, "0"),
             ("Ver outro dia (deixe vazio para usar hoje)", None, DATE)]
    for i, (k, v, nf) in enumerate(setup, 3):
        put(aj, f"A{i}", k)
        put(aj, f"B{i}", v, fl=YEL, al=mid, nf=nf, bd=under)
    if p["deadline"]:
        put(aj, "C8", "Com data final, a 4ª revisão cai na reta final.", font(color=SOFT))
    START, END, MIN, FINAL, OTHER = "Ajustes!$B$3", "Ajustes!$B$4", "Ajustes!$B$9", "Ajustes!$B$10", "Ajustes!$B$11"
    put(aj, "A13", "Semana padrão", font(bold=True, size=12), al=flat)
    header(aj, 14, ["Dia"] + [f"{i}º bloco" for i in range(1, width + 1)])
    for i, k in enumerate(DAYS):
        put(aj, f"A{15 + i}", DAY_PT[i])
        for j in range(width):
            slots = p["week"].get(k, [])
            put(aj, f"{L(2 + j)}{15 + i}", slots[j] if j < len(slots) else None, fl=YEL, al=mid, bd=under)
    GRID = f"Ajustes!$B$15:${L(1 + width)}$21"
    sp0 = 25
    put(aj, "A23", "Blocos especiais", font(bold=True, size=12), al=flat)
    header(aj, 24, ["Nome", "O que fazer", "Material", "Endereço"])
    doing = p["practice_kind"] == "doing"
    how = ("Faça de novo sem olhar o material e compare com o critério da prática" if doing
           else "Escreva o que lembra sem olhar, refaça parte da prática e confira")
    redo = "o que falhou" if doing else "o que errou"
    each = max(5, round((p["warmup_minutes"] or p["block_minutes"]) / (2 if p["warmup_minutes"] else 6)))
    fixed = [dict(name=REVIEW, do=f"Faça até 6 assuntos da lista Para revisar, de cima para baixo, cerca de "
                  f"{each} min cada. {how}. Depois ponha a data na próxima célula de Revisão."),
             dict(name=RECOVERY, do="Nada atrasado e nada para adiantar. Descanse ou refaça itens da aba Erros.")]
    if not any(REVIEW in v for v in p["week"].values()):
        fixed.pop(0)
    for i in range(SPECIAL_ROWS + 2):
        x = (fixed + p["special_blocks"])[i] if i < len(fixed + p["special_blocks"]) else {}
        link = x.get("link") or {}
        for col, v in zip("ABCD", (x.get("name"), x.get("do"), link.get("title"), link.get("url"))):
            put(aj, f"{col}{sp0 + i}", v, bd=under)
        if x.get("do"):
            aj.row_dimensions[sp0 + i].height = max(18, 14 * lines(x["do"], 40))
    sp1 = sp0 + SPECIAL_ROWS + 1
    SP = lambda c: f"Ajustes!${c}${sp0}:${c}${sp1}"
    dt0 = sp1 + 4
    put(aj, f"A{dt0 - 2}", "Datas importantes", font(bold=True, size=12), al=flat)
    header(aj, dt0 - 1, ["Data", "O que acontece", "Tipo: Livre, Troca o dia ou vazio"])
    dates = [(d(x["date"]), x["what"], KIND_PT[x.get("kind", "note")]) for x in p["dates"]]
    dates += [(d(x["due"]), f"Entrega: {x['name']}", "") for x in p["deliverables"] if x.get("due")]
    if p["deadline"] and d(p["deadline"]) not in [x[0] for x in dates]:
        dates.append((d(p["deadline"]), "Data final do plano", "Livre"))
    merged = {}
    for day, what, kind in sorted(dates, key=lambda x: x[0]):
        w0, k0 = merged.get(day, ("", ""))
        merged[day] = (f"{w0}. {what}" if w0 else what, k0 or kind)
    dates = [(k, *v) for k, v in merged.items()]
    dt1 = dt0 + DATE_ROWS - 1
    for i in range(DATE_ROWS):
        x = dates[i] if i < len(dates) else (None, None, None)
        for col, v in zip("ABC", x):
            put(aj, f"{col}{dt0 + i}", v or None, fl=YEL, nf=DATE if col == "A" else None, bd=under)
        aj.row_dimensions[dt0 + i].height = max(18, 14 * lines(x[1], 40))
    DT = lambda c: f"Ajustes!${c}${dt0}:${c}${dt1}"
    put(aj, "A12", "Código da aba Assuntos no Google Planilhas", font(color=SOFT))
    put(aj, "B12", None, nf="0", al=mid)
    put(aj, "C12", "Uso interno: liga os atalhos da aba Hoje.", font(color=SOFT))
    aj.column_dimensions["A"].width = 34
    aj.column_dimensions["B"].width = 44
    for j in range(3, max(6, width + 2)):
        aj.column_dimensions[L(j)].width = 24

    # ---- Assuntos
    r, first = 2, 3
    header(a, 1, COLS, "2F6DA5")
    heads, prev = {}, None
    for b in blocks:
        if b["subject"] != prev:
            heads[b["subject"]] = r
            prev, r = b["subject"], r + 1
        b["row"], r = r, r + 1
    last = r - 1
    R = lambda c: f"${c}${first}:${c}${last}"
    X = lambda c: f"Assuntos!{R(c)}"
    TODAY = "Hoje!$B$1"
    slot0, slot1 = 7, 6 + width
    SLOTS = f"Hoje!$B${slot0}:$B${slot1}"
    topics = max(b["tid"] for b in blocks)
    for s, h in heads.items():
        rows = [b["row"] for b in blocks if b["subject"] == s]
        main = [b["row"] for b in blocks if b["subject"] == s and not b["reserve"]]
        for i in range(1, 16):
            put(a, f"{L(i)}{h}", None, font(bold=True), PALE, wrap)
        a[f"A{h}"] = s
        a[f"B{h}"] = (f'=COUNT(B{main[0]}:B{main[-1]})&" de {len(main)}"' if main else "Reserva")
        a[f"F{h}"] = "Blocos feitos do plano principal. A Reserva fica no fim da matéria." if len(main) < len(rows) and main else None
        a.row_dimensions[h].height = 24
    for b in blocks:
        r, part, lastp = b["row"], b["part"], b["i"] == b["n"]
        r0 = r - b["i"] + 1
        put(a, f"A{r}", b["label"], bd=under)
        put(a, f"B{r}", b["typed"].get("Feito em"), fl=YEL, al=mid, nf=DATE, bd=under)
        put(a, f"C{r}", b["typed"].get("Nota de 0 a 10"), fl=YEL if lastp else None, al=mid, bd=under)
        put(a, f"P{r}", b["subject"])
        put(a, f"Q{r}", b["label"])
        put(a, f"R{r}", b["reserve"])
        put(a, f"AF{r}", b["slot"])
        put(a, f"AG{r}", b["review"])
        put(a, f"E{r}", "Reserva" if b["reserve"] else b["planned"], font(color=SOFT), al=mid, nf="dd/mm", bd=under)
        put(a, f"F{r}", part["do"], bd=under)
        for col, u, n, kind in zip("GHI", ("Z", "AA", "AB"), ("AC", "AD", "AE"), ("video", "reading", "practice")):
            url, text = material(part.get(kind))
            put(a, f"{u}{r}", url or None)
            put(a, f"{n}{r}", text or None)
            put(a, f"{col}{r}", f'=IF({u}{r}="",{n}{r}&"",HYPERLINK({u}{r},{n}{r}))',
                font(color="1A5FB4", underline="single") if url else font(), bd=under)
        for col, k in zip("JKLM", ("Revisão 1", "Revisão 2", "Revisão 3", "Revisão 4")):
            put(a, f"{col}{r}", b["typed"].get(k), fl=YEL if lastp else None, al=mid, nf=DATE, bd=under)
        put(a, f"O{r}", b["typed"].get("Anotações"), bd=under)
        todo = '"Reserva"' if b["reserve"] else f'IF(E{r}<{TODAY},"Atrasado",IF(E{r}={TODAY},"Hoje","Mais adiante"))'
        put(a, f"N{r}", None, al=mid, nf="dd/mm", bd=under)
        if lastp:
            put(a, f"S{r}", f'=IF(COUNT(B{r0}:B{r})={b["n"]},MAX(B{r0}:B{r}),"")', nf=DATE)
            k, seen = f"COUNT(J{r}:M{r})", f"MAX(S{r},J{r}:M{r})"
            gap = f"INDEX(Ajustes!$B$5:$B$8,{k}+1)"
            cand = f"{seen}+{gap}"
            low = f'AND(C{r}<>"",C{r}<{MIN})'
            if p["deadline"]:
                begin = f"({END}-{FINAL})"
                final = f"MIN({END}-1,MAX({begin}+MOD({b['tid']},MAX(1,{FINAL}-2)),{seen}+1))"
                n_int = "COUNT(Ajustes!$B$5:$B$7)"
                nxt = (f'IF(AND({k}<{n_int},OR({k}=0,{cand}<{begin})),IF({cand}<{END},{cand},""),'
                       f'IF({seen}<{begin},{final},""))')
                a[f"N{r}"] = f'=IF(S{r}="","",IF({low},IF({seen}+1<{END},{seen}+1,""),{nxt}))'
            else:
                a[f"N{r}"] = f'=IF(S{r}="","",IF({low},{seen}+1,IF({k}<COUNT(Ajustes!$B$5:$B$8),{cand},"")))'
            state = (f'IF(S{r}<>"",IF(N{r}="","Pronto",IF(N{r}<={TODAY},IF({low},"Refazer","Revisar"),"Em dia")),'
                     f'IF(B{r}<>"","Feito",{todo}))')
            put(a, f"X{r}", f'=IF(OR(D{r}="Revisar",D{r}="Refazer"),N{r}+IF(D{r}="Refazer",0,100000)+ROW()/10000,"")')
        else:
            state = f'IF(B{r}<>"","Feito",{todo})'
        put(a, f"D{r}", "=" + state, font(bold=True), al=mid, bd=under)
        put(a, f"T{r}", f'=IF(OR(B{r}="",B{r}={TODAY}),1,0)')
        put(a, f"V{r}", (f'=IF(T{r}=1,SUMIFS({R("T")},{R("AF")},AF{r},{R("R")},"")+SUMIFS(T${first}:T{r},AF${first}:AF{r},AF{r},R${first}:R{r},">0"),0)'
                         if b["reserve"] else f'=IF(T{r}=1,SUMIFS(T${first}:T{r},AF${first}:AF{r},AF{r},R${first}:R{r},""),0)'))
        put(a, f"U{r}", f'=IF(T{r}=1,AF{r}&"|"&V{r},"")')
        # recovery order: late blocks by date, then the next ones (when "ahead"), then the Reserve
        ahead = f"100000+E{r}+ROW()/10000" if p["recovery_extra"] == "ahead" else '""'
        rec = f"200000+R{r}*100+{b['i']}" if b["reserve"] else f'IF(E{r}<{TODAY},E{r}+ROW()/10000,{ahead})'
        put(a, f"W{r}", f'=IF(AND(T{r}=1,V{r}>COUNTIF({SLOTS},AF{r})),{rec},"")')
        put(a, f"Y{r}", f'=IF(D{r}="Atrasado",E{r}+ROW()/10000,"")')
        a.row_dimensions[r].outlineLevel = 1
        a.row_dimensions[r].height = max(32, 13.5 * max(
            lines(b["label"], 34), lines(part["do"], 50),
            *(lines(material(part.get(k))[1], 24) for k in ("video", "reading", "practice"))) + 6)
    a.sheet_properties.outlinePr.summaryBelow = False
    for i, w in enumerate([34, 13, 9, 13, 10, 50, 26, 26, 26, 12, 12, 12, 12, 11, 30], 1):
        a.column_dimensions[L(i)].width = w
    for i in range(16, len(COLS) + 1):
        a.column_dimensions[L(i)].hidden = True
    a.freeze_panes = "B2"
    tones = {"Atrasado": ("FBE3DF", "A33A2C"), "Refazer": ("FBE3DF", "A33A2C"), "Revisar": ("FFEFC2", "8A5A00"),
             "Hoje": ("DDEBF8", "1F5A92"), "Pronto": ("DDF1E4", "1E6B3C"), "Em dia": ("DDF1E4", "1E6B3C"),
             "Feito": ("DDF1E4", "1E6B3C"), "Reserva": ("ECEAF4", "5B4A8A")}

    def paint(ws, rng, cell):
        for k, (bg, fg) in tones.items():
            ws.conditional_formatting.add(rng, FormulaRule(formula=[f'{cell}="{k}"'], fill=PatternFill(
                "solid", bgColor=bg, fgColor=bg), font=Font(color=fg, bold=True)))
    paint(a, f"D{first}:D{last}", f"$D{first}")
    dv = DataValidation(type="date", operator="greaterThan", formula1="36526", allow_blank=True,
                        showErrorMessage=True, errorTitle="Data", error="Escreva uma data, como 05/01/2027.")
    nv = DataValidation(type="decimal", operator="between", formula1="0", formula2="10", allow_blank=True,
                        showErrorMessage=True, errorTitle="Nota", error="Escreva um número de 0 a 10.")
    a.add_data_validation(dv)
    a.add_data_validation(nv)
    dv.add(f"B{first}:B{last}")
    dv.add(f"J{first}:M{last}")
    nv.add(f"C{first}:C{last}")

    # ---- Hoje
    I = lambda c, r: f"INDEX(Assuntos!${c}$1:${c}${last},$I{r})"
    NAME = lambda r: f'IF({I("P", r)}={I("AF", r)},"",{I("P", r)}&": ")&{I("Q", r)}'
    review_rows = 4 if p["warmup_minutes"] else 8
    put(hj, "A1", "Hoje", font(bold=True, size=16, color=TEAL))
    put(hj, "B1", f"=IF({OTHER}<>\"\",{OTHER},MAX(TODAY(),{START}))", font(bold=True, size=14),
        al=Alignment(horizontal="left", vertical="center"), nf=DATE)
    if p["deadline"]:
        put(hj, "C1", f'=IF(B1<{END},IF({END}-B1=1,"Falta 1 dia","Faltam "&({END}-B1)&" dias")&" para a data final","O plano terminou")', font(bold=True))
    put(hj, "A2", "Aviso do dia", font(color=SOFT))
    put(hj, "B2", f'=IFERROR(INDEX({DT("B")},MATCH(B1,{DT("A")},0)),"Nenhum aviso")')
    put(hj, "A3", "Próxima data", font(color=SOFT))
    put(hj, "B3", f'=IFERROR(SMALL({DT("A")},COUNTIF({DT("A")},"<="&B1)+1),"Nenhuma")', nf=DATE,
        al=Alignment(horizontal="left", vertical="center"))
    put(hj, "C3", f'=IFERROR(INDEX({DT("B")},MATCH(B3,{DT("A")},0)),"")')
    for rng in ("B2:H2", "C1:H1", "C3:H3"):
        hj.merge_cells(rng)
    kind = f'IFERROR(INDEX({DT("C")},MATCH(B1,{DT("A")},0))&"","")'
    closed = f'IF(B1>={END},"Livre",' if p["deadline"] else "IF(FALSE,\"\","
    put(hj, "I1", f'={closed}IF({kind}<>"",{kind},IF(INDEX({GRID},WEEKDAY(B1,2),1)="","Folga","Normal")))')
    put(hj, "A5", "O que estudar hoje", font(bold=True, size=12), al=flat)
    if p["warmup_minutes"]:
        n_rev = f"$I${slot1 + 3}"
        put(hj, "D5", f'=IF(OR($I$1<>"Normal",{n_rev}=0),"",'
                      f'"Antes, {p["warmup_minutes"]} min na lista Para revisar, de cima para baixo.")', font(bold=True, color="8A5A00"), al=flat)
    header(hj, 6, ["Bloco", "Matéria", "Assunto", "O que fazer", "Vídeo", "Leitura", "Prática", "Terminou?"])
    for n in range(1, width + 1):
        r = slot0 + n - 1
        off = f'IF($I$1="Folga","Dia sem estudo",$B$2)' if n == 1 else '""'
        put(hj, f"A{r}", f'=IF(AND(B{r}="",{n}>1),"","{n}º")', font(color=SOFT), al=mid, bd=under)
        put(hj, f"B{r}", f'=IF($I$1="Normal",INDEX({GRID},WEEKDAY($B$1,2),{n})&"","")', font(bold=True), bd=under)
        rank = f"COUNTIF($B${slot0}:$B{r},$B{r})"
        put(hj, f"I{r}", f'=IF(B{r}="","",IF(B{r}="{RECOVERY}",IFERROR(MATCH(SMALL({X("W")},{rank}),{X("W")},0)+{first - 1},""),'
                         f'IFERROR(MATCH(B{r}&"|"&{rank},{X("U")},0)+{first - 1},"")))')
        sp = f'MATCH(B{r},{SP("A")},0)'
        put(hj, f"C{r}", f'=IF($I$1<>"Normal",{off},IF(B{r}="","",IF(I{r}<>"",{NAME(r)},IF(B{r}="{REVIEW}",'
                         f'IF($I${slot1 + 3}=0,"Nada para revisar hoje",$I${slot1 + 3}&IF($I${slot1 + 3}=1," assunto para revisar"," assuntos para revisar")),'
                         f'IF(ISNUMBER({sp}),B{r},"Tudo feito nesta matéria")))))', bd=under)
        put(hj, f"D{r}", f'=IF(B{r}="","",IF(I{r}<>"",{I("F", r)},IF(AND(B{r}="{REVIEW}",$I${slot1 + 3}=0),'
                         f'"Adiante o próximo assunto ou refaça itens da aba Erros.",IFERROR(INDEX({SP("B")},{sp}),'
                         f'"Use o bloco para refazer o que errou nesta matéria."))))', bd=under)
        for col, u, t in (("E", "Z", "AC"), ("F", "AA", "AD"), ("G", "AB", "AE")):
            spec = (f'IFERROR(IF(INDEX({SP("D")},{sp})="",INDEX({SP("C")},{sp})&"",HYPERLINK(INDEX({SP("D")},{sp}),'
                    f'INDEX({SP("C")},{sp}))),"")') if col == "G" else '""'
            put(hj, f"{col}{r}", f'=IF(B{r}="","",IF(I{r}="",{spec},IF({I(u, r)}="",{I(t, r)}&"",'
                                 f'HYPERLINK({I(u, r)},{I(t, r)}))))', font(color="1A5FB4"), bd=under)
            put(hj, f"{chr(ord(col) + 5)}{r}", f'=IF(I{r}="",IF({spec}="",0,1),IF({I(u, r)}="",0,1))')
        go = f'IF(Ajustes!$B$12="","Assuntos, linha "&I{r},HYPERLINK("#gid="&Ajustes!$B$12&"&range=B"&I{r},"Pôr a data"))'
        put(hj, f"H{r}", f'=IF(I{r}="","",IF({I("B", r)}<>"","Feito",{go}))', font(bold=True, color=TEAL), al=mid, bd=under)
        hj.row_dimensions[r].height = 84
    r = slot1 + 1
    put(hj, f"A{r}", "Não terminou um bloco? Deixe sem data. Ele volta no próximo espaço da mesma matéria.", font(italic=True, color=SOFT))
    hj.merge_cells(f"A{r}:H{r}")
    hj.row_dimensions[r].height = 22
    rv = slot1 + 3
    put(hj, f"A{rv}", "Para revisar", font(bold=True, size=12), al=flat)
    put(hj, f"I{rv}", f'=COUNT({X("X")})')
    header(hj, rv + 1, ["Situação", "Matéria", "Assunto", "Como revisar", "Última nota", "Leitura", "Prática", "Fez?"], "B07A10")
    for n in range(1, review_rows + 1):
        r = rv + 1 + n
        put(hj, f"I{r}", f'=IFERROR(MATCH(SMALL({X("X")},{n}),{X("X")},0)+{first - 1},"")')
        empty = '"Nada para revisar"' if n == 1 else '""'
        put(hj, f"A{r}", f'=IF(I{r}="",{empty},{I("D", r)})', font(bold=True), al=mid, bd=under)
        put(hj, f"B{r}", f'=IF(I{r}="","",{I("P", r)})', bd=under)
        put(hj, f"C{r}", f'=IF(I{r}="","",{I("Q", r)})', bd=under)
        put(hj, f"D{r}", f'=IF(I{r}="","",IF(A{r}="Refazer","Nota baixa. Reveja só {redo}, refaça a prática, troque a nota '
                         f'e ponha a data da revisão.",IF({I("AG", r)}="","{how}",{I("AG", r)})&". Depois ponha a data da revisão."))', bd=under)
        put(hj, f"E{r}", f'=IF(I{r}="","",IF({I("C", r)}="","Sem nota",{I("C", r)}))', al=mid, bd=under)
        for col, u, t in (("F", "AA", "AD"), ("G", "AB", "AE")):
            put(hj, f"{col}{r}", f'=IF(I{r}="","",IF({I(u, r)}="",{I(t, r)}&"",HYPERLINK({I(u, r)},{I(t, r)})))',
                font(color="1A5FB4"), bd=under)
            put(hj, f"{chr(ord(col) + 5)}{r}", f'=IF(I{r}="",0,IF({I(u, r)}="",0,1))')
        put(hj, f"H{r}", f'=IF(I{r}="","",IF(Ajustes!$B$12="","Assuntos, linha "&I{r},HYPERLINK("#gid="&Ajustes!$B$12&'
                         f'"&range=J"&I{r}&":M"&I{r},"Pôr a data")))', font(bold=True, color=TEAL), al=mid, bd=under)
        hj.row_dimensions[r].height = 58
    paint(hj, f"A{rv + 2}:A{rv + 1 + review_rows}", f"$A{rv + 2}")
    lt = rv + review_rows + 3
    put(hj, f"A{lt}", "Atrasados", font(bold=True, size=12), al=flat)
    put(hj, f"I{lt}", f'=COUNT({X("Y")})')
    put(hj, f"C{lt}", f'=IF(I{lt}>{LATE_ROWS},"Os {LATE_ROWS} mais antigos de "&I{lt},"")', font(color=SOFT))
    header(hj, lt + 1, ["Previsto", "Matéria", "Assunto", "Quando volta", "", "", "", ""], "A33A2C")
    for n in range(1, LATE_ROWS + 1):
        r = lt + 1 + n
        put(hj, f"I{r}", f'=IFERROR(MATCH(SMALL({X("Y")},{n}),{X("Y")},0)+{first - 1},"")')
        empty = '"Nada atrasado"' if n == 1 else '""'
        put(hj, f"A{r}", f'=IF(I{r}="",{empty},TEXT({I("E", r)},"dd/mm"))', al=mid, bd=under)
        put(hj, f"B{r}", f'=IF(I{r}="","",{I("P", r)})', bd=under)
        put(hj, f"C{r}", f'=IF(I{r}="","",{I("Q", r)})', bd=under)
        put(hj, f"D{r}", f'=IF(I{r}="","",IF(COUNTIF($I${slot0}:$I${slot1},I{r})>0,"Já está no plano de hoje",'
                         f'"No próximo espaço da matéria"&IF(COUNTIF({GRID},"{RECOVERY}")>0," ou na Recuperação","")))', bd=under)
        hj.row_dimensions[r].height = 32
    pg = lt + LATE_ROWS + 3
    put(hj, f"A{pg}", "Progresso", font(bold=True, size=12), al=flat)
    header(hj, pg + 1, ["Feitos", "Matéria", "Andamento", "Média das notas", "Reserva", "", "", ""], "4B5563")
    for n, s in enumerate(list(heads) + ["Total"], 1):
        r = pg + 1 + n
        rs = [b for b in blocks if s in (b["subject"], "Total")]
        tot, res = sum(not b["reserve"] for b in rs), sum(bool(b["reserve"]) for b in rs)
        cond = "" if s == "Total" else f',{X("P")},B{r}'
        done = f'COUNTIFS({X("B")},">0",{X("R")},""{cond})'
        put(hj, f"A{r}", f'={done}&" de {tot}"', al=mid, bd=under)
        put(hj, f"B{r}", s, font(bold=True), bd=under)
        put(hj, f"C{r}", f'=REPT("█",ROUND(20*{done}/{max(1, tot)},0))&REPT("░",20-ROUND(20*{done}/{max(1, tot)},0))',
            font(color=TEAL, name="Courier New"), bd=under)
        avg = f'AVERAGE({X("C")})' if s == "Total" else f'AVERAGEIFS({X("C")},{X("P")},B{r})'
        put(hj, f"D{r}", f'=IFERROR(ROUND({avg},1),"Sem nota ainda")', al=mid, bd=under)
        put(hj, f"E{r}", f'=COUNTIFS({X("B")},">0",{X("R")},">0"{cond})&" de {res}"' if res else "Sem Reserva", al=mid, bd=under)
        hj.row_dimensions[r].height = 24
    for i, w in enumerate([13, 22, 36, 50, 26, 28, 28, 18], 1):
        hj.column_dimensions[L(i)].width = w
    for c in "IJKL":
        hj.column_dimensions[c].hidden = True
    for rng, cell in ((f"E{slot0}:G{slot1}", f"J{slot0}"), (f"F{rv + 2}:G{rv + 1 + review_rows}", f"K{rv + 2}")):
        hj.conditional_formatting.add(rng, FormulaRule(formula=[f"{cell}=0"], font=Font(color=INK)))
    hj.freeze_panes = "A2"
    hj.row_dimensions[1].height = 30
    hj.row_dimensions[2].height = 32

    # ---- Erros
    header(er, 1, ["Data", "Matéria", "Assunto", "O que errei ou onde travei", "Por quê", "O que lembrar", "Refiz em"], "A33A2C")
    for r in range(2, 302):
        for i in range(1, 8):
            put(er, f"{L(i)}{r}", None, nf=DATE if i in (1, 7) else None, bd=under)
    for i, w in enumerate([13, 22, 30, 44, 34, 44, 13], 1):
        er.column_dimensions[L(i)].width = w
    er.freeze_panes = "A2"
    for i, row in enumerate(old_tabs.get("Erros", [])[:300], 2):
        for j, v in enumerate(row[:7], 1):
            if v not in (None, ""):
                er.cell(i, j).value = v

    # ---- Simulados or Entregas
    if p["exam"]:
        sec = p["exam"]["sections"]
        z = len(sec)
        c0, c1, g = L(3), L(2 + z), L(3 + z)
        header(av, 1, ["Prova", "Data"] + [f"Acertos: {x['name']}" for x in sec] + ["Nota", "O que revisar", "Gabarito"], "9A7411")
        put(av, "A2", "Peso por questão", font(color=SOFT))
        put(av, "A3", "Questões na prova", font(color=SOFT))
        for j, x in enumerate(sec, 3):
            put(av, f"{L(j)}2", x.get("weight", 1), al=mid)
            put(av, f"{L(j)}3", x["questions"], al=mid)
        put(av, f"{g}3", f"=SUMPRODUCT({c0}3:{c1}3,{c0}2:{c1}2)", al=mid)
        papers = p["exam"].get("papers", [])
        for i in range(max(12, len(papers) + 6)):
            r = 4 + i
            x = papers[i] if i < len(papers) else {}
            c = put(av, f"A{r}", x.get("title"), bd=under)
            if x.get("url"):
                c.value, c.font = f'=HYPERLINK("{x["url"]}","{x["title"]}")', font(color="1A5FB4", underline="single")
            for j in range(2, 3 + z):
                put(av, f"{L(j)}{r}", None, fl=YEL, al=mid, nf=DATE if j == 2 else None, bd=under)
            put(av, f"{g}{r}", f'=IF(COUNT({c0}{r}:{c1}{r})<{z},"",SUMPRODUCT({c0}{r}:{c1}{r},{c0}$2:{c1}$2))', al=mid, bd=under)
            put(av, f"{L(4 + z)}{r}", None, bd=under)
            c = put(av, f"{L(5 + z)}{r}", None, bd=under)
            if x.get("answers_url"):
                c.value, c.font = f'=HYPERLINK("{x["answers_url"]}","Gabarito")', font(color="1A5FB4", underline="single")
        widths = [34, 13] + [14] * z + [12, 40, 16]
        kept, typed = old_tabs.get("Simulados", [])[2:], list(range(2, 3 + z)) + [4 + z]
    else:
        header(av, 1, ["Entrega", "Prevista para", "Pronta quando", "Feita em", "Nota de 0 a 10",
                       "Link do que fiz", "O que melhorar"], "9A7411")
        for i in range(max(12, len(p["deliverables"]) + 4)):
            r = 2 + i
            x = p["deliverables"][i] if i < len(p["deliverables"]) else {}
            for col, v in zip("ABC", (x.get("name"), d(x.get("due")), x.get("done_when"))):
                put(av, f"{col}{r}", v, nf=DATE if col == "B" else None, bd=under, al=mid if col == "B" else wrap)
            for col in "DEFG":
                put(av, f"{col}{r}", None, fl=YEL, nf=DATE if col == "D" else None, bd=under)
            av.row_dimensions[r].height = max(24, 14 * max(lines(x.get("done_when"), 58), lines(x.get("name"), 32)) + 6)
        widths = [34, 14, 60, 13, 10, 34, 40]
        kept, typed = old_tabs.get("Entregas", []), [4, 5, 6, 7]
    base = 4 if p["exam"] else 2
    for i, row in enumerate(kept):
        for j in typed:
            if j <= len(row) and row[j - 1] not in (None, ""):
                av.cell(base + i, j).value = row[j - 1]
    for i, w in enumerate(widths, 1):
        av.column_dimensions[L(i)].width = w
    av.freeze_panes = "B2"

    # ---- Como usar
    many = lambda n, w: f"{n} {w}" + ("s" if n != 1 else "")
    m1, m2, m3 = p["split"]
    res = sorted({(b["reserve"], b["topic"], b["n"]) for b in blocks if b["reserve"]})
    main_n = sum(not b["reserve"] for b in blocks)
    has_rec = any(RECOVERY in v for v in p["week"].values())
    rec_days = [DAY_PT[i].lower() for i, k in enumerate(DAYS) if RECOVERY in p["week"].get(k, [])]
    rd = p["review_days"]
    when = f"{rd[0]} dia depois" if rd[0] == 1 else f"{rd[0]} dias depois"
    when += "".join(f", {x} dias depois da anterior" for x in rd[1:])
    if p["deadline"]:
        when += f" e nos últimos {p['final_days']} dias antes da data final"
    text = [("O dia a dia em 4 passos", None),
            ("1. Abra Hoje", "A aba Hoje monta o dia: o que estudar, com o material de cada bloco, o que revisar e o que atrasou."),
            ("2. Terminou o bloco", "Vá à linha indicada na aba Assuntos e escreva a data de hoje na célula amarela Feito em. No computador, Ctrl e ponto e vírgula preenchem a data."),
            ("3. Terminou o assunto", ("Dê uma nota de 0 a 10: 10 é cumprir o critério da prática sem olhar o material. " if doing else "Dê uma nota de 0 a 10 para a prática, sem consulta. Em questões, são os acertos em 10. ") + "A planilha marca as revisões."),
            ("4. Errou ou travou", "Anote na aba Erros, com o motivo. " + ("Fez uma prova inteira? Anote na aba Simulados." if p["exam"] else "Terminou uma entrega? Anote na aba Entregas.")),
            (f"Como render em {p['block_minutes']} minutos", None),
            (f"{m1} min: aprender", "Use o que a linha indica. Quando ela traz um trecho ou umas páginas, é só isso, não o material inteiro."),
            (f"{m2} min: praticar", "Faça, com o critério da prática como alvo. É a parte que mais ensina." if doing else "Faça a prática sem consultar. É a parte que mais ajuda a lembrar depois."),
            (f"{m3} min: corrigir", "Compare com o critério, entenda o que falhou e anote." if doing else "Confira, entenda cada erro e anote o que lembrar."),
            ("Assunto que não cabe em um bloco", None),
            ("Partes", "Cada linha vale um bloco. Assunto grande está dividido em partes, cada uma com o seu material. Ele só entra em revisão quando todas têm data."),
            ("Não acabou a tempo", "Deixe a linha sem data. Ela volta no próximo espaço da mesma matéria, antes de qualquer assunto novo."),
            ("Revisões", None),
            ("Quando", f"Cada assunto volta {when}. A lista Para revisar mostra os que venceram." + (f" Ela ocupa os primeiros {p['warmup_minutes']} min do dia, antes do bloco." if p["warmup_minutes"] else "")),
            ("Como", f"{how}. Depois ponha a data na próxima célula de Revisão, da esquerda para a direita. " + ("Não coube tudo? O resto continua na lista amanhã." if p["warmup_minutes"] else "Passou de 6 na lista? Faça os 6 primeiros. O resto continua lá amanhã.")),
            ("Situação Refazer", f"Aparece quando a nota ficou abaixo de {p['min_score']}. Reveja só {redo}, refaça a prática, troque a nota pela nova e ponha a data da revisão."),
            ("Se atrasar", None),
            ("Perdeu um dia", "Não dobre o dia seguinte. O plano continua de onde parou, sem pular nada."
             + ("" if has_rec else " As datas previstas ficam para trás. Passou de uma semana? Peça ao Claude para refazer as datas a partir de hoje."))]
    if has_rec:
        text.append(("Recuperação", f"Acontece em: {', '.join(rec_days)}. Primeiro entra o que atrasou, do mais antigo ao mais novo."
                     + (" Sem atraso, ela adianta os próximos blocos." if p["recovery_extra"] == "ahead"
                        else " A Reserva só entra quando tudo o que atrasou já tem lugar." if res else "")))
    if p["short_day"]:
        text.append(("Dia curto", "Faça nesta ordem e pare quando o tempo acabar: " + ", ".join(p["short_day"]) + "."))
    if res:
        text += [("O que é a Reserva", None),
                 ("O que são", f"{many(len(res), 'assunto')}, {many(sum(x[2] for x in res), 'bloco')} no total, sem data marcada. O plano principal tem {main_n} blocos."),
                 ("Eles voltam?", "Só se sobrar tempo: " + ("na Recuperação, quando não há mais nada atrasado, ou " if has_rec and p["recovery_extra"] == "reserve" else "") + "quando o plano principal da matéria já acabou."),
                 ("E se não sobrar tempo?", "Ficam de fora. Assunto da Reserva nunca conta como atrasado."),
                 ("Ordem de entrada", "; ".join(f"{i}) {t}" for i, t, _ in res) + ".")]
    text += [("De onde vem o método", None),
             ("Praticar sem consulta e revisar em dias separados", "Foram as duas técnicas com maior efeito na análise de 242 estudos de Donoghue e Hattie, de 2021."),
             ("Intervalo entre revisões", "O estudo de Cepeda e colegas, de 2008, mostrou que o melhor intervalo cresce com o tempo até a hora de usar o que se aprendeu."),
             ("Limite", "São médias, quase todas de testes de memória com prazo curto. A divisão do tempo foi montada para este plano: se algo não render, mude em Ajustes.")]
    doubts = [f"{b['label']} ({k})" for b in blocks for k, m in (("vídeo", "video"), ("leitura", "reading"), ("prática", "practice"))
              if (b["part"].get(m) or {}).get("unverified")]
    if doubts:
        p["notes"].insert(0, dict(title="Links não testados", text="Não deu para abrir o material em si, só a página que leva a ele: "
                                  + "; ".join(doubts[:12]) + (f" e mais {len(doubts) - 12}" if len(doubts) > 12 else "") + "."))
    if p["notes"]:
        text.append(("Sobre este plano", None))
        text += [(x["title"], x["text"]) for x in p["notes"]]
    put(cu, "A1", "Como usar", font(bold=True, size=16, color=TEAL))
    put(cu, "A2", p["goal"], font(color=SOFT))
    cu.merge_cells("A2:B2")
    cu.row_dimensions[2].height = max(20, 14 * lines(p["goal"], 120))
    r = 4
    for k, v in text:
        if v is None:
            put(cu, f"A{r}", k, font(bold=True, color=TEAL, size=12), PALE, flat)
            put(cu, f"B{r}", None, fl=PALE)
            cu.row_dimensions[r].height = 24
        else:
            put(cu, f"A{r}", k, font(bold=True), bd=under)
            put(cu, f"B{r}", v, bd=under)
            cu.row_dimensions[r].height = max(22, 14 * max(lines(v, 92), lines(k, 28)) + 6)
        r += 1
    cu.column_dimensions["A"].width = 32
    cu.column_dimensions["B"].width = 100

    for ws in wb.worksheets:
        ws.page_setup.orientation, ws.page_setup.fitToHeight = "landscape", 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
    wb.properties.title = p["title"]
    wb.calculation.fullCalcOnLoad = True
    wb.save(out)
    cached = cache_values(out)
    print(f"{out}: {main_n} blocks, {sum(x[2] for x in res)} in the Reserve, {topics} topics")
    if not cached:
        print("NOTE no LibreOffice here: phone previews show empty cells until a spreadsheet app opens the file")
    for k, v in lost.items():
        print(f"NOT KEPT {k[0]} / {k[1]}: {v}")


# --------------------------------------------------------- LibreOffice helpers

def recalc(src, folder):
    exe = shutil.which("soffice") or shutil.which("libreoffice")
    if not exe:
        return None
    out = Path(folder) / "calc"
    out.mkdir(exist_ok=True)
    subprocess.run([exe, f"-env:UserInstallation=file://{folder}/profile", "--headless", "--convert-to", "xlsx",
                    "--outdir", str(out), str(src)], check=True, capture_output=True, timeout=240)
    res = out / Path(src).name
    return res if res.exists() else None


def cache_values(path):
    """Write LibreOffice's results next to the formulas, so previews are not blank."""
    from openpyxl import load_workbook
    with tempfile.TemporaryDirectory() as tmp:
        try:
            calc = recalc(Path(path).resolve(), tmp)
        except (subprocess.SubprocessError, OSError):
            calc = None
        if not calc:
            return False
        val = load_workbook(calc, data_only=True)
        fresh = Path(tmp) / "fresh.xlsx"
        with zipfile.ZipFile(path) as src, zipfile.ZipFile(fresh, "w", zipfile.ZIP_DEFLATED) as dst:
            for item in src.infolist():
                data = src.read(item)
                m = re.fullmatch(r"xl/worksheets/sheet(\d+)\.xml", item.filename)
                if m:
                    ws = val.worksheets[int(m[1]) - 1]

                    def fix(c):
                        v = ws[c[1]].value
                        if isinstance(v, bool):
                            t, v = "b", int(v)
                        elif isinstance(v, (datetime, date)):
                            v = v if isinstance(v, datetime) else datetime.combine(v, datetime.min.time())
                            t, v = "n", (v - datetime(1899, 12, 30)).total_seconds() / 86400
                        elif isinstance(v, (int, float)):
                            t = "n"
                        else:
                            t, v = "str", escape(v or "")
                        return f'<c r="{c[1]}"{c[2]} t="{t}"><f>{c[3]}</f><v>{v}</v></c>'
                    data = re.sub(r'<c r="([A-Z]+\d+)"((?: s="\d+")?)(?: t="\w+")?><f>(.*?)</f><v\s*/?>(?:</v>)?</c>',
                                  fix, data.decode("utf-8")).encode("utf-8")
                dst.writestr(item, data)
        shutil.copy(fresh, path)
    return True


# ---------------------------------------------------------------------- test

def test(p, path):
    """Fill a copy with made-up progress, recalculate, and compare with what the rules promise."""
    from openpyxl import load_workbook
    if not (shutil.which("soffice") or shutil.which("libreoffice")):
        sys.exit("No LibreOffice: test by hand in the target app, with the scenarios in references/plan-format.md")
    blocks = blocks_of(p)
    schedule(p, blocks)
    fails, ran, jobs = [], 0, []
    main = [b for b in blocks if not b["reserve"]]
    week = [x for x in study_days(p, d(p["start"]), (d(p["deadline"]) or d(p["start"]) + timedelta(days=60)) - timedelta(days=1))]
    head = {n: i for i, n in enumerate(COLS, 1)}

    def run(*scenario):
        jobs.append(scenario)

    def play(name, day, fill, checks):
        with tempfile.TemporaryDirectory() as tmp:
            wb = load_workbook(path)
            wb["Ajustes"]["B11"] = day
            a, row = wb["Assuntos"], {}
            for r in range(3, a.max_row + 1):
                if a.cell(r, head["Nome completo"]).value:
                    row[(a.cell(r, head["Matéria"]).value, a.cell(r, head["Nome completo"]).value)] = r
                    for c in ("Feito em", "Nota de 0 a 10", "Revisão 1", "Revisão 2", "Revisão 3", "Revisão 4"):
                        a.cell(r, head[c]).value = None
            for b in blocks:
                b["row"] = row[(b["subject"], b["label"])]
            for b, col, v in fill:
                a.cell(b["row"], head[col]).value = v
            f = Path(tmp) / "t.xlsx"
            wb.save(f)
            v = load_workbook(recalc(f, tmp), data_only=True)
            bad = [f"{ws.title}!{c.coordinate}={c.value}" for ws in v for rw in ws.iter_rows() for c in rw
                   if isinstance(c.value, str) and re.match(r"#(REF|N/A|VALUE|NAME|DIV|NUM)|Err:", c.value)]
            h, at = v["Hoje"], v["Assuntos"]
            slots = []
            for r in range(7, 7 + max(len(x) for x in p["week"].values())):
                i = h.cell(r, 9).value
                slots.append((h.cell(r, 2).value or "", at.cell(i, head["Nome completo"]).value if i else h.cell(r, 3).value or "", i))
            top = {str(h.cell(r, 1).value): r for r in range(1, h.max_row + 1) if h.cell(r, 1).value}
            view = dict(slots=slots, state=lambda b: at.cell(b["row"], 4).value, next=lambda b: at.cell(b["row"], 14).value,
                        reviews=h.cell(top["Para revisar"], 9).value, late=h.cell(top["Atrasados"], 9).value,
                        first_review=h.cell(top["Para revisar"] + 2, 3).value)
            return name, [("no formula errors", not bad, bad[:3])] + checks(view)

    subj = {s["slot"] for s in p["subjects"]}
    day1, slots1 = week[0]

    def expected(day_slots, done, late_from=None):
        """Labels the subject slots must show, given the set of done blocks."""
        used, out = Counter(), []
        for s in day_slots:
            if s in subj:
                q = sorted((b for b in blocks if b["slot"] == s and id(b) not in done), key=lambda b: bool(b["reserve"]))
                out.append(q[used[s]]["label"] if used[s] < len(q) else "Tudo feito nesta matéria")
                used[s] += 1
        return out
    shown = lambda v: [c for s, c, _ in v["slots"] if s in subj]

    run("first day", day1, [], lambda v: [
        ("each slot shows the first block of its subject", shown(v) == expected(slots1, set()), shown(v)),
        ("nothing is late", v["late"] == 0, v["late"]), ("nothing to review", v["reviews"] == 0, v["reviews"])])

    did = [b for b in main if b["planned"] == day1]
    day2, slots2 = week[1]
    gap = p["review_days"][0]
    whole = [b for b in did if b["i"] == b["n"] and b["n"] <= sum(x["tid"] == b["tid"] for x in did)]
    fill = [(b, "Feito em", day1) for b in did] + [(b, "Nota de 0 a 10", 9) for b in whole]
    due = len(whole) if (day2 - day1).days >= gap else 0
    run("second day, day 1 done", day2, fill, lambda v: [
        ("the subjects move on", shown(v) == expected(slots2, {id(b) for b in did}), shown(v)),
        ("only finished topics come up for review", v["reviews"] == due, (v["reviews"], due)),
        ("nothing is late", v["late"] == 0, v["late"])])

    k = min(len(week) - 1, next((i for i, (x, s) in enumerate(week) if i > 1 and RECOVERY in s), 3))
    day_k, slots_k = week[k]
    behind = [b for b in main if b["planned"] < day_k]

    def missed(v):
        idx = [i for _, _, i in v["slots"] if i not in (None, "")]
        out = [("every missed block counts as late", v["late"] == len(behind), (v["late"], len(behind))),
               ("no topic is skipped", shown(v) == expected(slots_k, set()), shown(v)),
               ("no block shows up twice", len(idx) == len(set(idx)), idx)]
        rec = [i for s, _, i in v["slots"] if s == RECOVERY]
        today_rows = {i for s, _, i in v["slots"] if s in subj}
        want = [b["row"] for b in sorted(behind, key=lambda b: (b["planned"], b["row"])) if b["row"] not in today_rows]
        if rec:
            out.append(("recovery starts with the oldest late block", rec[:len(want)] == want[:len(rec)], (rec, want[:3])))
        return out
    run(f"nothing done until {day_k:%d/%m}", day_k, [], missed)

    t = next((b for b in main if b["i"] == b["n"]), None)
    parts = [b for b in main if b["tid"] == t["tid"]]
    base = [(b, "Feito em", day1) for b in parts]
    later = day1 + timedelta(days=max(gap, 1))
    run("low score", later, base + [(t, "Nota de 0 a 10", p["min_score"] - 1)], lambda v: [
        ("the topic asks to be redone", v["state"](t) == "Refazer", v["state"](t)),
        ("and leads the review list", v["first_review"] == t["label"], v["first_review"])])
    run("redone with a good score", later, base + [(t, "Nota de 0 a 10", 10), (t, "Revisão 1", later)], lambda v: [
        ("the topic leaves the list", v["state"](t) in ("Em dia", "Pronto"), v["state"](t))])
    if len(parts) > 1:
        run("one part missing", later, base[1:], lambda v: [
            ("an unfinished topic is not reviewed", v["reviews"] == 0, v["reviews"])])

    res = [b for b in blocks if b["reserve"]]
    dayz = next((x for x, s in reversed(week) if RECOVERY in s), week[-1][0])
    slz = dict(week)[dayz]
    fill = [(b, "Feito em", b["planned"]) for b in main if b["planned"] < dayz]
    ahead = {id(b) for b in main if b["planned"] < dayz}

    def end(v):
        out = [("nothing is late", v["late"] == 0, v["late"]),
               ("the subjects show what is left", shown(v) == expected(slz, ahead), shown(v))]
        rec = [c for s, c, _ in v["slots"] if s == RECOVERY]
        if rec and (res or p["recovery_extra"] == "ahead"):
            on = set(shown(v))
            pull = sorted(res, key=lambda b: (b["reserve"], b["i"]))
            if p["recovery_extra"] == "ahead":
                pull = sorted((b for b in main if id(b) not in ahead), key=lambda b: (b["planned"], b["row"])) + pull
            want = [b["label"] for b in pull if b["label"] not in on]
            out.append(("recovery pulls what comes next, in order", rec[:len(want)] == want[:len(rec)], (rec, want[:3])))
        if p["deadline"]:
            dl = d(p["deadline"])
            n = [v["next"](b) for b in main if b["i"] == b["n"] and v["next"](b)]
            out.append(("no review falls on or after the deadline", all(x.date() < dl for x in n), n[:3]))
        return out
    run(f"on schedule until {dayz:%d/%m}", dayz, fill, end)

    with ThreadPoolExecutor(4) as pool:
        for name, got in pool.map(lambda j: play(*j), jobs):
            for what, ok, info in got:
                ran += 1
                print(("ok   " if ok else "FAIL ") + f"{name}: {what}" + ("" if ok else f"  -> {info}"))
                if not ok:
                    fails.append(what)
    print(f"{ran - len(fails)} of {ran} checks passed")
    return not fails


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["check", "build", "test"])
    ap.add_argument("plan")
    ap.add_argument("xlsx", nargs="?")
    ap.add_argument("--keep", help="existing workbook whose typed progress is copied over")
    ap.add_argument("--from", dest="start", help="replan what is not done yet from this date")
    x = ap.parse_args()
    p = load(x.plan)
    if x.command != "check" and not x.xlsx:
        ap.error("name the .xlsx file")
    if x.command == "check":
        sys.exit(0 if check(p) else 1)
    if x.command == "build":
        build(p, x.xlsx, x.keep, d(x.start))
    else:
        sys.exit(0 if test(p, x.xlsx) else 1)


if __name__ == "__main__":
    main()
