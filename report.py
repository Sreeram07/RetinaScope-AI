
"""PDF report for one RetinaScope AI scan record."""

import io
from pathlib import Path

from PIL import Image

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image as RLImage
)

from common import ADVICE, DISCLAIMER, CLINICAL_NOTE, GRADES


GRADE_COLORS = [
    "#22c55e",
    "#84cc16",
    "#f59e0b",
    "#f97316",
    "#ef4444"
]


def _fit(path, width):
    w, h = Image.open(path).size
    return RLImage(
        str(path),
        width=width,
        height=width * h / w
    )


def _fmt(v, unit=""):
    return "-" if v is None else f"{v:g}{unit}"


def build_pdf(rec, data_dir):

    data_dir = Path(data_dir)

    ss = getSampleStyleSheet()

    h1 = ParagraphStyle(
        "h1",
        parent=ss["Title"],
        fontSize=16,
        textColor=colors.HexColor("#1e1b4b"),
        alignment=0
    )

    h2 = ParagraphStyle(
        "h2",
        parent=ss["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#4338ca"),
        spaceBefore=10
    )

    small = ParagraphStyle(
        "small",
        parent=ss["Normal"],
        fontSize=8,
        textColor=colors.grey
    )

    body = ss["Normal"]

    g = int(rec["grade"])
    gc = colors.HexColor(GRADE_COLORS[g])

    buf = io.BytesIO()

    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title="DR Screening Report"
    )

    report_id = rec.get("id", str(rec.get("_id", "")))

    created_at = rec.get("created_at", "-")

    if hasattr(created_at, "strftime"):
        created_at = created_at.strftime("%Y-%m-%d %H:%M")

    el = [
        Paragraph("RetinaScope AI: DR Screening Report", h1),
        Paragraph(
            f"Report #{report_id} &nbsp;|&nbsp; "
            f"Generated for scan on {created_at}",
            small
        )
    ]

    if rec.get("mode") == "demo":
        el.append(
            Paragraph(
                "<font color='#dc2626'><b>"
                "DEMO MODE: results are placeholders, "
                "not model output.</b></font>",
                body
            )
        )

    el += [
        Spacer(1, 6),
        Paragraph("Patient", h2)
    ]

    info = [
        [
            "Name",
            rec.get("patient_name") or "-",
            "Age",
            _fmt(rec.get("age"), " y")
        ],
        [
            "Sex",
            {1: "Male", 0: "Female"}.get(rec.get("sex"), "-"),
            "Diabetes duration",
            _fmt(rec.get("dm_duration"), " y")
        ],
        [
            "HbA1c",
            _fmt(rec.get("hba1c"), " %"),
            "Blood pressure (SBP)",
            _fmt(rec.get("sbp"), " mmHg")
        ],
        [
            "BMI",
            _fmt(rec.get("bmi")),
            "Notes",
            (rec.get("notes") or "-")[:60]
        ]
    ]

    t = Table(
        info,
        colWidths=[
            28 * mm,
            50 * mm,
            38 * mm,
            50 * mm
        ],
        hAlign="LEFT"
    )

    t.setStyle(
        TableStyle([
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("TEXTCOLOR", (0, 0), (0, -1), colors.grey),
            ("TEXTCOLOR", (2, 0), (2, -1), colors.grey),
            (
                "LINEBELOW",
                (0, 0),
                (-1, -1),
                0.25,
                colors.lightgrey
            )
        ])
    )

    el += [
        t,
        Paragraph("Result", h2)
    ]

    res = Table(
        [[
            Paragraph(
                f"<font color='white' size=16>"
                f"<b>Grade {g}: {rec['label']}</b></font>",
                body
            ),
            Paragraph(
                f"Confidence: "
                f"<b>{rec['confidence'] * 100:.1f}%</b>",
                body
            )
        ]],
        colWidths=[100 * mm, 66 * mm]
    )

    res.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (0, 0), gc),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8)
        ])
    )

    el += [
        res,
        Spacer(1, 6),
        Paragraph(ADVICE[g], body),
        Paragraph("Images", h2)
    ]

    ip = data_dir / "uploads" / rec["image_file"]
    hp = data_dir / "heatmaps" / rec["heatmap_file"]

    if ip.exists() and hp.exists():

        imgs = Table(
            hAlign="LEFT",
            data=[
                [
                    _fit(ip, 62 * mm),
                    _fit(hp, 62 * mm)
                ],
                [
                    Paragraph("Fundus image", small),
                    Paragraph(
                        "Grad-CAM: regions that drove the prediction",
                        small
                    )
                ]
            ]
        )

        el.append(imgs)

    probs = rec.get("probs") or {}
    shap = rec.get("shap") or {}

    ts = TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        (
            "LINEBELOW",
            (0, 0),
            (-1, -1),
            0.25,
            colors.lightgrey
        )
    ])

    pt = Table(
        [
            [k, f"{v * 100:.1f}%"]
            for k, v in probs.items()
        ],
        colWidths=[42 * mm, 22 * mm]
    )

    pt.setStyle(ts)

    left = [
        Paragraph("Class probabilities", h2),
        pt
    ]

    right = []

    if shap:

        st = Table(
            [
                [k, f"{v:+.5f}"]
                for k, v in shap.items()
            ],
            colWidths=[42 * mm, 22 * mm]
        )

        st.setStyle(ts)

        right = [
            Paragraph(
                "Clinical factors (effect on probability)",
                h2
            ),
            st
        ]

        if CLINICAL_NOTE:
            right.append(
                Paragraph(CLINICAL_NOTE, small)
            )

    two = Table(
        [[left, right]],
        colWidths=[84 * mm, 84 * mm]
    )

    two.setStyle(
        TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP")
        ])
    )

    el.append(two)

    el += [
        Spacer(1, 12),
        Paragraph(DISCLAIMER, small)
    ]

    doc.build(el)

    return buf.getvalue()
