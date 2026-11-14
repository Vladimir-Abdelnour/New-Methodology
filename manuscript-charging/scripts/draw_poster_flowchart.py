"""Draw poster 05: four-stage methodology flowchart on a 4:3 canvas.

Stage 4 reads left to right. Saved at 16 × 12 in, 300 dpi (4800 × 3600 px)
without tight cropping so the ratio is the layout, not padded whitespace.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

from evload.paths import Paths
from evload.progress import log

FIG_W = 16.0
FIG_H = 12.0
DPI = 300

INK = "#0F172A"
FRAME_FILL = "#F8FAFC"
FRAME_EDGE = "#94A3B8"
INPUT_FILL = "#DBEAFE"
INPUT_EDGE = "#2563EB"
PROCESS_FILL = "#FEF3C7"
PROCESS_EDGE = "#D97706"
OUTPUT_FILL = "#DCFCE7"
OUTPUT_EDGE = "#16A34A"
JOIN_FILL = "#E0F2FE"
JOIN_EDGE = "#0369A1"
METRIC_FILL = "#F3E8FF"
METRIC_EDGE = "#7E22CE"

MERMAID = r'''flowchart TB

    subgraph TOP[" "]
        direction LR

        subgraph S1["1. EV Adoption"]
            direction TB
            A1["Inputs
Registrations, demographics,
incentives, scenarios"]
            P1["Downscale history
to tracts"]
            P2["Calibrate 2050
adoption levels"]
            P3["Fit logistic
growth curves"]
            O1["Output
Tract EV counts"]
            A1 --> P1 --> P2 --> P3 --> O1
        end

        subgraph S2["2. Geospatial Assignment"]
            direction TB
            A2["Inputs
Utility territories,
substations, census geography"]
            P4["Create Voronoi
service areas"]
            P5["Assign tract EVs
to census blocks"]
            P6["Aggregate EVs
to substations"]
            O2["Output
Substation EV counts"]
            A2 --> P4 --> P5 --> P6 --> O2
        end

        subgraph S3["3. Charging Profiles"]
            direction TB
            A3["Inputs
EVI-Pro Lite, VMT,
climate, fleet mix"]
            P7["Build charging
profile library"]
            P8["Blend county-specific
profiles"]
            P9["Apply managed charging
scenarios"]
            O3["Output
15-min load profiles"]
            A3 --> P7 --> P8 --> P9 --> O3
        end
    end

    O1 --> J["Integrate
Where EVs grow × Where they connect × When they charge"]
    O2 --> J
    O3 --> J

    subgraph S4["4. Substation Loading Analysis"]
        direction LR
        P10["Construct substation EV load"]
        P11["Quantify incremental loading"]
        subgraph MET[" "]
            direction TB
            M1["Peak power increase"]
            M2["Energy throughput increase"]
            M3["Peak deferral potential"]
        end
        P12["Compare by year, location, and scenario"]
        subgraph OUT[" "]
            direction TB
            O4["High-load substations"]
            O5["Managed-charging opportunity areas"]
        end
        J --> P10 --> P11 --> MET --> P12 --> OUT
    end

    classDef input fill:#DBEAFE,stroke:#2563EB,color:#0F172A,stroke-width:1.5px;
    classDef process fill:#FEF3C7,stroke:#D97706,color:#0F172A,stroke-width:1.5px;
    classDef output fill:#DCFCE7,stroke:#16A34A,color:#0F172A,stroke-width:1.5px;
    classDef integration fill:#E0F2FE,stroke:#0369A1,color:#0F172A,stroke-width:2.5px;
    classDef metric fill:#F3E8FF,stroke:#7E22CE,color:#0F172A,stroke-width:1.5px;

    class A1,A2,A3 input;
    class P1,P2,P3,P4,P5,P6,P7,P8,P9,P10,P11,P12 process;
    class O1,O2,O3,O4,O5 output;
    class J integration;
    class M1,M2,M3 metric;

    style TOP fill:none,stroke:none
    style MET fill:none,stroke:none
    style OUT fill:none,stroke:none
'''


@dataclass(frozen=True)
class Box:
    x: float
    y: float
    w: float
    h: float

    @property
    def cx(self) -> float:
        return self.x + self.w / 2

    @property
    def cy(self) -> float:
        return self.y + self.h / 2

    @property
    def left(self) -> tuple[float, float]:
        return self.x, self.cy

    @property
    def right(self) -> tuple[float, float]:
        return self.x + self.w, self.cy

    @property
    def top(self) -> tuple[float, float]:
        return self.cx, self.y + self.h

    @property
    def bottom(self) -> tuple[float, float]:
        return self.cx, self.y


def apply_style() -> None:
    mpl.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Arial", "Helvetica Neue", "Helvetica", "DejaVu Sans"],
            "font.size": 11,
            "text.color": INK,
            "figure.facecolor": "white",
            "savefig.facecolor": "white",
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
        }
    )


def add_round_box(
    ax: mpl.axes.Axes,
    box: Box,
    text: str,
    fill: str,
    edge: str,
    *,
    size: float = 11.0,
    weight: str = "normal",
    lw: float = 1.6,
    radius: float = 0.10,
) -> Box:
    ax.add_patch(
        FancyBboxPatch(
            (box.x, box.y),
            box.w,
            box.h,
            boxstyle=f"round,pad=0.012,rounding_size={radius}",
            facecolor=fill,
            edgecolor=edge,
            linewidth=lw,
            mutation_aspect=1,
            clip_on=False,
        )
    )
    ax.text(
        box.cx,
        box.cy,
        text,
        ha="center",
        va="center",
        fontsize=size,
        fontweight=weight,
        color=INK,
        linespacing=1.22,
    )
    return box


def add_frame(
    ax: mpl.axes.Axes,
    box: Box,
    title: str,
    *,
    title_ha: str = "left",
) -> None:
    ax.add_patch(
        FancyBboxPatch(
            (box.x, box.y),
            box.w,
            box.h,
            boxstyle="round,pad=0.01,rounding_size=0.08",
            facecolor=FRAME_FILL,
            edgecolor=FRAME_EDGE,
            linewidth=1.15,
            mutation_aspect=1,
            clip_on=False,
        )
    )
    tx = box.x + box.w - 0.20 if title_ha == "right" else box.x + 0.18
    ax.text(
        tx,
        box.y + box.h - FRAME_TITLE_H / 2,
        title,
        ha=title_ha,
        va="center",
        fontsize=14.5,
        fontweight="bold",
        color=INK,
    )


def add_arrow(
    ax: mpl.axes.Axes,
    start: tuple[float, float],
    end: tuple[float, float],
    *,
    lw: float = 1.35,
    color: str = "#334155",
    rad: float = 0.0,
) -> None:
    ax.add_patch(
        FancyArrowPatch(
            start,
            end,
            arrowstyle="-|>",
            mutation_scale=14,
            linewidth=lw,
            color=color,
            connectionstyle=f"arc3,rad={rad}",
            shrinkA=2.0,
            shrinkB=3.5,
            clip_on=False,
            zorder=3,
        )
    )


MARGIN = 0.28
COL_GAP = 0.16
FRAME_TITLE_H = 0.36
FRAME_PAD_X = 0.14
FRAME_PAD_TOP = 0.10
FRAME_PAD_BOT = 0.14

COL_BOX_H = 0.76
COL_BOX_GAP = 0.10
COL_N = 5
COL_STACK_H = COL_N * COL_BOX_H + (COL_N - 1) * COL_BOX_GAP
TOP_FRAME_H = FRAME_TITLE_H + FRAME_PAD_TOP + COL_STACK_H + FRAME_PAD_BOT

JOIN_H = 0.92

S4_MAIN_H = 1.05
S4_METRIC_H = 0.68
S4_METRIC_GAP = 0.10
S4_METRIC_STACK = 3 * S4_METRIC_H + 2 * S4_METRIC_GAP
S4_OUTPUT_H = 0.88
S4_OUTPUT_GAP = 0.14
S4_OUTPUT_STACK = 2 * S4_OUTPUT_H + S4_OUTPUT_GAP
S4_CONTENT_H = max(S4_MAIN_H, S4_METRIC_STACK, S4_OUTPUT_STACK)
S4_FRAME_H = FRAME_TITLE_H + FRAME_PAD_TOP + S4_CONTENT_H + FRAME_PAD_BOT
S4_PAD_X = 0.16
S4_ARROW_GAP = 0.38


def vstack_top_down(
    x: float,
    w: float,
    y_top: float,
    n: int,
    box_h: float,
    gap: float,
) -> list[Box]:
    boxes: list[Box] = []
    y = y_top - box_h
    for _ in range(n):
        boxes.append(Box(x, y, w, box_h))
        y -= box_h + gap
    return boxes


def column_stack(frame: Box, n: int, box_h: float, gap: float) -> list[Box]:
    inner_x = frame.x + FRAME_PAD_X
    inner_w = frame.w - 2 * FRAME_PAD_X
    y_top = frame.y + frame.h - FRAME_TITLE_H - FRAME_PAD_TOP
    return vstack_top_down(inner_x, inner_w, y_top, n, box_h, gap)


def draw_column(
    ax: mpl.axes.Axes,
    frame: Box,
    title: str,
    labels: list[tuple[str, str]],
) -> list[Box]:
    add_frame(ax, frame, title)
    boxes = column_stack(frame, len(labels), COL_BOX_H, COL_BOX_GAP)
    kinds = {
        "input": (INPUT_FILL, INPUT_EDGE, 11.0, "normal", 1.55),
        "process": (PROCESS_FILL, PROCESS_EDGE, 11.0, "normal", 1.55),
        "output": (OUTPUT_FILL, OUTPUT_EDGE, 11.0, "normal", 1.55),
    }
    drawn: list[Box] = []
    for box, (text, kind) in zip(boxes, labels, strict=True):
        fill, edge, size, weight, lw = kinds[kind]
        drawn.append(add_round_box(ax, box, text, fill, edge, size=size, weight=weight, lw=lw))
    for a, b in zip(drawn, drawn[1:]):
        add_arrow(ax, a.bottom, b.top)
    return drawn


def draw_flowchart(ax: mpl.axes.Axes) -> None:
    usable_w = FIG_W - 2 * MARGIN
    col_w = (usable_w - 2 * COL_GAP) / 3

    stack_h = TOP_FRAME_H + JOIN_H + S4_FRAME_H
    gap_v = (FIG_H - 2 * MARGIN - stack_h) / 2

    y_s4 = MARGIN
    y_join = y_s4 + S4_FRAME_H + gap_v
    y_top = y_join + JOIN_H + gap_v

    col_labels = [
        (
            "1. EV Adoption",
            [
                ("Inputs\nRegistrations, demographics,\nincentives, scenarios", "input"),
                ("Downscale history\nto tracts", "process"),
                ("Calibrate 2050\nadoption levels", "process"),
                ("Fit logistic\ngrowth curves", "process"),
                ("Output\nTract EV counts", "output"),
            ],
        ),
        (
            "2. Geospatial Assignment",
            [
                ("Inputs\nUtility territories,\nsubstations, census geography", "input"),
                ("Create Voronoi\nservice areas", "process"),
                ("Assign tract EVs\nto census blocks", "process"),
                ("Aggregate EVs\nto substations", "process"),
                ("Output\nSubstation EV counts", "output"),
            ],
        ),
        (
            "3. Charging Profiles",
            [
                ("Inputs\nEVI-Pro Lite, VMT,\nclimate, fleet mix", "input"),
                ("Build charging\nprofile library", "process"),
                ("Blend county-specific\nprofiles", "process"),
                ("Apply managed charging\nscenarios", "process"),
                ("Output\n15-min load profiles", "output"),
            ],
        ),
    ]
    outputs: list[Box] = []
    for i, (title, labels) in enumerate(col_labels):
        frame = Box(MARGIN + i * (col_w + COL_GAP), y_top, col_w, TOP_FRAME_H)
        boxes = draw_column(ax, frame, title, labels)
        outputs.append(boxes[-1])

    join = add_round_box(
        ax,
        Box(MARGIN, y_join, usable_w, JOIN_H),
        "Integrate   ·   Where EVs grow  ×  Where they connect  ×  When they charge",
        JOIN_FILL,
        JOIN_EDGE,
        size=13.5,
        weight="bold",
        lw=2.2,
        radius=0.16,
    )
    for out in outputs:
        add_arrow(ax, out.bottom, (out.cx, join.y + join.h), lw=1.5)

    s4 = Box(MARGIN, y_s4, usable_w, S4_FRAME_H)
    add_frame(ax, s4, "4. Substation Loading Analysis", title_ha="right")

    inner_x = s4.x + S4_PAD_X
    inner_w = s4.w - 2 * S4_PAD_X
    content_bot = s4.y + FRAME_PAD_BOT
    n_cols = 5
    col_inner_w = (inner_w - (n_cols - 1) * S4_ARROW_GAP) / n_cols
    xs = [inner_x + i * (col_inner_w + S4_ARROW_GAP) for i in range(n_cols)]

    main_y = content_bot + (S4_CONTENT_H - S4_MAIN_H) / 2
    p10 = add_round_box(
        ax,
        Box(xs[0], main_y, col_inner_w, S4_MAIN_H),
        "Construct\nsubstation EV load",
        PROCESS_FILL,
        PROCESS_EDGE,
        size=12.0,
    )
    p11 = add_round_box(
        ax,
        Box(xs[1], main_y, col_inner_w, S4_MAIN_H),
        "Quantify\nincremental loading",
        PROCESS_FILL,
        PROCESS_EDGE,
        size=12.0,
    )
    metric_labels = (
        "Peak power\nincrease",
        "Energy throughput\nincrease",
        "Peak deferral\npotential",
    )
    metric_y_top = content_bot + (S4_CONTENT_H + S4_METRIC_STACK) / 2
    metrics = [
        add_round_box(ax, box, text, METRIC_FILL, METRIC_EDGE, size=11.0)
        for box, text in zip(
            vstack_top_down(xs[2], col_inner_w, metric_y_top, 3, S4_METRIC_H, S4_METRIC_GAP),
            metric_labels,
            strict=True,
        )
    ]
    p12 = add_round_box(
        ax,
        Box(xs[3], main_y, col_inner_w, S4_MAIN_H),
        "Compare by year,\nlocation, and scenario",
        PROCESS_FILL,
        PROCESS_EDGE,
        size=12.0,
    )
    out_labels = ("High-load\nsubstations", "Managed-charging\nopportunity areas")
    output_y_top = content_bot + (S4_CONTENT_H + S4_OUTPUT_STACK) / 2
    s4_outs = [
        add_round_box(ax, box, text, OUTPUT_FILL, OUTPUT_EDGE, size=11.5)
        for box, text in zip(
            vstack_top_down(xs[4], col_inner_w, output_y_top, 2, S4_OUTPUT_H, S4_OUTPUT_GAP),
            out_labels,
            strict=True,
        )
    ]

    add_arrow(ax, (p10.cx, join.y), p10.top, lw=1.5)
    add_arrow(ax, p10.right, p11.left)
    for metric in metrics:
        add_arrow(ax, p11.right, metric.left)
        add_arrow(ax, metric.right, p12.left)
    for out in s4_outs:
        add_arrow(ax, p12.right, out.left)


def main() -> None:
    apply_style()
    paths = Paths()
    out_dir = paths.out_figures / "poster"
    out_dir.mkdir(parents=True, exist_ok=True)

    fig, ax = plt.subplots(figsize=(FIG_W, FIG_H), dpi=DPI)
    ax.set_xlim(0, FIG_W)
    ax.set_ylim(0, FIG_H)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.subplots_adjust(left=0, right=1, top=1, bottom=0)
    draw_flowchart(ax)

    png_path = out_dir / "poster_05_methodology_flowchart.png"
    fig.savefig(png_path, dpi=DPI, facecolor="white", bbox_inches=None, pad_inches=0)
    plt.close(fig)

    mmd_path = out_dir / "poster_05_methodology_flowchart.mmd"
    mmd_path.write_text(MERMAID)
    log(f"  wrote {png_path} ({int(FIG_W * DPI)}×{int(FIG_H * DPI)} px, 4:3)")
    log(f"  wrote {mmd_path}")


if __name__ == "__main__":
    main()
