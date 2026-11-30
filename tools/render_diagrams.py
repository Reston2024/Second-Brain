#!/usr/bin/env python3
"""Generate every view of the workflow from workflow/workflow.yaml.

Outputs (default --out-dir project/diagrams):
  workflow.mmd               Mermaid flowchart (renders in GitHub and most editors)
  whiteboard-elements.json   element list for a Claude Whiteboard
  steps-and-gates.md         the step and gate tables the skill reads
  workflow-poster.png        portrait poster (needs matplotlib; skipped if absent)

--check regenerates the text outputs in memory and exits 1 if any file on disk
differs, so a diagram can never drift from the workflow definition.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import wf

OWNER_LABEL = {"you": "You", "claude": "Claude", "reviewer": "Reviewer agent", "ci": "CI"}


def node_id(x: str) -> str:
    return "S" + x if x[0].isdigit() or x == "R" else x


def steps_by_id(d):
    return {s["id"]: s for s in d["steps"]}


def mermaid(d: dict) -> str:
    st, gt = steps_by_id(d), wf.gate_map(d)
    out = ["%% Generated from workflow/workflow.yaml - do not edit by hand", "flowchart TD"]
    out += ["  classDef you fill:#1f4fa3,color:#fff,stroke:#7aa7ff",
            "  classDef claude fill:#0f6b5e,color:#fff,stroke:#5fd3bf",
            "  classDef ci fill:#3a3f4b,color:#fff,stroke:#9aa3b5",
            "  classDef reviewer fill:#4b2e83,color:#fff,stroke:#b39bff",
            "  classDef gate fill:#c2541c,color:#fff,stroke:#ffb38a"]
    for phase in d["phases"]:
        out.append(f'  subgraph {phase["id"]}["{phase["name"]}"]')
        for s in d["steps"]:
            if s["phase"] == phase["id"]:
                tag = " (if flagged)" if s.get("conditional") == "regulatory_flags" else ""
                out.append(f'    {node_id(s["id"])}["{s["id"]} {s["name"]}{tag}<br/>{OWNER_LABEL[s["owner"]]}"]:::{s["owner"]}')
        for g in d["gates"]:
            after = g["after"]
            ph = st[after]["phase"] if after in st else st["13"]["phase"]
            if ph == phase["id"]:
                out.append(f'    {g["id"]}{{"{g["id"]} {g["name"]}"}}:::gate')
        out.append("  end")
    chain = [x for row in d["flow"] for x in row]
    for a, b in zip(chain, chain[1:]):
        out.append(f"  {node_id(a)} --> {node_id(b)}")
    for g in d["gates"]:
        out.append(f'  {g["id"]} -. hold .-> {node_id(g["on_hold"])}')
    for r in d["rework"]:
        if r["from"] != "any_gate":
            out.append(f'  {node_id(r["from"])} -. "{r["when"]}" .-> {node_id(r["to"])}')
    return "\n".join(out) + "\n"


def steps_md(d: dict) -> str:
    lines = ["<!-- Generated from workflow/workflow.yaml - do not edit by hand -->",
             f"# Steps and gates (workflow v{d['version']})", "",
             "| Step | Phase | Owner | What happens | Outputs | Skills invoked |",
             "| --- | --- | --- | --- | --- | --- |"]
    for s in d["steps"]:
        cond = f" (only if {s['conditional']})" if s.get("conditional") else ""
        lines.append(f"| {s['id']} {s['name']}{cond} | {s['phase']} | {OWNER_LABEL[s['owner']]} | "
                     f"{s['does']} | {', '.join(s.get('outputs', []))} | {', '.join(s.get('skills', [])) or '-'} |")
    lines += ["", "| Gate | After | Approver | Mechanism | Hold if | On hold go to |",
              "| --- | --- | --- | --- | --- | --- |"]
    for g in d["gates"]:
        lines.append(f"| {g['id']} {g['name']} | {g['after']} | {OWNER_LABEL[g['approver']]} | "
                     f"{g['mechanism']} | {'; '.join(g['hold_if'])} | {g['on_hold']} |")
    lines += ["", "## Rework routes"]
    for r in d["rework"]:
        lines.append(f"- {r['from']} -> {r['to']}: {r['when']}")
    lines += ["", "## Tiers"]
    for k, t in d["tiers"].items():
        skip = f"; fast lane skips steps {', '.join(t['skip_steps'])}" if t.get("fast_lane") else ""
        lines.append(f"- Tier {k} {t['name']}: {t['examples']}{skip}{'; ' + t['extra'] if t.get('extra') else ''}")
    return "\n".join(lines) + "\n"


def whiteboard(d: dict) -> str:
    """Rows of 6 at 254-unit pitch, as used on the shared Whiteboard."""
    colors = {"you": "blue", "claude": "green", "reviewer": "purple", "ci": "white"}
    st, gt = steps_by_id(d), wf.gate_map(d)
    chain = [x for row in d["flow"] for x in row] + ["R"]
    els, n = [], 0
    for i, item in enumerate(chain):
        n += 1
        x, y = (i % 6) * 254, (i // 6) * 260
        if item in gt:
            g = gt[item]
            els.append({"id": f"e{n}", "type": "shape", "kind": "diamond", "x": x, "y": y - 15, "w": 190,
                        "h": 150, "color": "peach", "size": "small",
                        "text": f"**{g['id']}**\n{g['name']}"})
        else:
            s = st[item]
            els.append({"id": f"e{n}", "type": "shape", "kind": "rounded", "x": x, "y": y, "w": 190,
                        "h": 120, "color": colors[s["owner"]], "size": "small",
                        "text": f"**{s['id']} {s['name']}**\n{s['does'][:80]}"})
    return json.dumps({"generated_from": "workflow/workflow.yaml", "version": d["version"],
                       "elements": els}, indent=1) + "\n"


def poster(d: dict, path: Path) -> bool:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.patches import FancyBboxPatch
    except ImportError:
        return False
    bg, ink, lime, mute, gate_c = "#111318", "#f2f2f2", "#d7ff5a", "#a9a9c8", "#ffb38a"
    import textwrap
    st, gt = steps_by_id(d), wf.gate_map(d)
    layout = []
    for phase in d["phases"]:
        items = [s for s in d["steps"] if s["phase"] == phase["id"]]
        gates = [g for g in d["gates"] if (st.get(g["after"], st["13"]))["phase"] == phase["id"]]
        rows = (len(items) + 1) // 2
        layout.append((phase, items, gates, rows, 6 + rows * 5.2 + len(gates) * 3.6))
    total = 34 + sum(h + 2 for *_, h in layout) + 6
    fig = plt.figure(figsize=(8, 8 * total / 100), dpi=200)
    fig.patch.set_facecolor(bg)
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 100); ax.set_ylim(0, total); ax.axis("off")
    ax.text(5, total - 6, "BRAINSTORM", fontsize=34, fontweight="bold", color=ink, va="top")
    ax.text(5, total - 14, "TO PRODUCTION", fontsize=34, fontweight="bold", color=lime, va="top")
    ax.text(5, total - 22.5, f"/project-intake <name>   workflow v{d['version']}", fontsize=9,
            color=mute, family="monospace")
    y = total - 26
    for phase, items, gates, rows, h in layout:
        ax.add_patch(FancyBboxPatch((4, y - h), 92, h, boxstyle="round,pad=0,rounding_size=1.2",
                                    fc="#1a1d24", ec="#2c313c", lw=1))
        ax.text(6, y - 2.6, phase["name"].upper(), fontsize=10, fontweight="bold", color=lime, va="center")
        ax.text(94, y - 2.6, phase["roles"].upper(), fontsize=6.5, color=mute, ha="right",
                va="center", family="monospace")
        for k, s in enumerate(items):
            cx, cy = 6 + (k % 2) * 45, y - 7 - (k // 2) * 5.2
            who = " - you" if s["owner"] == "you" else ""
            ax.text(cx, cy, f"{s['id']}", fontsize=7, color=mute, family="monospace", va="center")
            ax.text(cx + 4.5, cy, f"{s['name']}{who}", fontsize=9, fontweight="bold", color=ink, va="center")
            ax.text(cx + 4.5, cy - 2.2, textwrap.shorten(s["does"], 70, placeholder="..."),
                    fontsize=5.6, color=mute, va="center")
        gy = y - 6 - rows * 5.2 - 1
        for g in gates:
            ax.add_patch(FancyBboxPatch((6, gy - 1.4), 88, 2.8, boxstyle="round,pad=0,rounding_size=0.6",
                                        fc="#2a211d", ec="none"))
            ax.text(7.5, gy, g["id"], fontsize=8, fontweight="bold", color="#111318", va="center",
                    bbox=dict(boxstyle="round,pad=0.25", fc=gate_c, ec="none"))
            ax.text(14, gy, g["name"], fontsize=7.5, fontweight="bold", color=ink, va="center")
            ax.text(52, gy, textwrap.shorten("Hold: " + "; ".join(g["hold_if"]), 74, placeholder="..."),
                    fontsize=5.6, color=gate_c, va="center")
            gy -= 3.6
        y -= h + 2
    ax.text(5, max(y - 1, 2), "Rework returns to the affected step. Material changes reopen approvals.",
            fontsize=7, color=mute)
    fig.savefig(path, facecolor=bg)
    plt.close(fig)
    return True


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out-dir", default="project/diagrams")
    ap.add_argument("--steps-md", default=None, help="extra path for steps-and-gates.md (e.g. skill references)")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    root = wf.repo_root()
    d = wf.load_workflow(root)
    out = (root / args.out_dir)
    texts = {out / "workflow.mmd": mermaid(d), out / "whiteboard-elements.json": whiteboard(d),
             out / "steps-and-gates.md": steps_md(d)}
    if args.steps_md:
        texts[Path(args.steps_md).resolve()] = steps_md(d)
    if args.check:
        drift = [str(p) for p, t in texts.items() if not p.exists() or p.read_text(encoding="utf-8") != t]
        if drift:
            print("DRIFT: regenerate with render_diagrams.py:\n  " + "\n  ".join(drift))
            return 1
        print("diagrams match workflow.yaml")
        return 0
    out.mkdir(parents=True, exist_ok=True)
    for p, t in texts.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(t, encoding="utf-8")
    made = poster(d, out / "workflow-poster.png")
    print(f"wrote {len(texts)} text views" + (" and poster" if made else " (poster skipped: no matplotlib)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
