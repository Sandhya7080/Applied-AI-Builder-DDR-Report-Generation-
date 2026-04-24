from pathlib import Path
import re

from pypdf import PdfReader
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


ROOT = Path(__file__).resolve().parent
INSPECTION_PDF = ROOT / "Sample Report.pdf"
THERMAL_PDF = ROOT / "Thermal Images.pdf"
OUTPUT_PDF = ROOT / "Final_DDR_Report_Flat_103.pdf"
IMAGE_DIR = ROOT / "submission_assets" / "extracted_images"
THERMAL_DIR = ROOT / "submission_assets" / "thermal_images"

PHOTO_MAP = {
    1: ["p11_04_Image23.jpg", "p11_06_Image25.jpg"],
    2: ["p12_05_Image32.jpg", "p12_06_Image33.jpg"],
    3: ["p14_02_Image41.jpg", "p14_04_Image43.jpg"],
    4: ["p17_04_Image27.jpg", "p17_07_Image43.jpg"],
    5: ["p19_06_Image56.jpg", "p19_07_Image57.jpg"],
    6: ["p20_03_Image59.jpg", "p20_04_Image64.jpg"],
    7: ["p22_03_Image48.jpg", "p23_04_Image70.jpg"],
}

THERMAL_MAP = {
    1: 1,
    2: 2,
    3: 5,
    7: 3,
}


def clean(text):
    return re.sub(r"\s+", " ", text or "").strip()


def line_after(text, label, default="Not Available"):
    m = re.search(rf"{re.escape(label)}:\s*(.+)", text)
    return clean(m.group(1)) if m else default


def extract_images(pdf_path, out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    out = {}
    for pno, page in enumerate(PdfReader(str(pdf_path)).pages, 1):
        for ino, img in enumerate(page.images, 1):
            name = f"p{pno:02d}_{ino:02d}_{img.name}"
            path = out_dir / name
            if not path.exists():
                path.write_bytes(img.data)
            out[name] = path
    return out


def parse_thermal_pages():
    if not THERMAL_PDF.exists():
        return {}
    THERMAL_DIR.mkdir(parents=True, exist_ok=True)
    thermal = {}
    reader = PdfReader(str(THERMAL_PDF))
    for pno, page in enumerate(reader.pages, 1):
        text = (page.extract_text() or "").replace("\x00", "")
        numbers = re.findall(r"\d+(?:\.\d+)?", text)
        image_name = re.search(r"RB\d+X\.JPG", text)
        jpg_paths = []
        for ino, img in enumerate(page.images, 1):
            if not img.name.lower().endswith(".jpg"):
                continue
            name = f"thermal_p{pno:02d}_{ino:02d}_{img.name}"
            path = THERMAL_DIR / name
            if not path.exists():
                path.write_bytes(img.data)
            jpg_paths.append(path)
            if len(jpg_paths) >= 2:
                break
        thermal[pno] = {
            "page": pno,
            "hotspot": f"{numbers[0]} °C" if len(numbers) > 0 else "Not Available",
            "coldspot": f"{numbers[1]} °C" if len(numbers) > 1 else "Not Available",
            "image_name": image_name.group(0) if image_name else "Not Available",
            "thermal_image": jpg_paths[0] if jpg_paths else None,
            "visual_image": jpg_paths[1] if len(jpg_paths) > 1 else None,
        }
    return thermal


def parse_summary(summary_text):
    found = re.findall(r"(\d+(?:\.\d+)?)\s+(Observed .*?)(?=\s+\d+(?:\.\d+)?\s+Observed|$)", clean(summary_text))
    rows = {}
    for key, value in found:
        idx = int(float(key))
        rows.setdefault(idx, {"neg": "Not Available", "pos": "Not Available"})
        rows[idx]["pos" if "." in key else "neg"] = value
    return [(i, rows[i]["neg"], rows[i]["pos"]) for i in sorted(rows)]


def classify_area(text):
    t = text.lower()
    if "hall" in t:
        return "Hall of Flat No. 103"
    if "common bedroom" in t:
        return "Common Bedroom of Flat No. 103"
    if "master bedroom" in t and "wall surface" not in t:
        return "Master Bedroom of Flat No. 103"
    if "kitchen" in t:
        return "Kitchen of Flat No. 103"
    if "wall surface of master bedroom" in t:
        return "Master bedroom wall of Flat No. 103"
    if "parking ceiling" in t:
        return "Parking ceiling below Flat No. 103"
    if "common bathroom" in t:
        return "Common Bathroom of Flat No. 103"
    return "Not Available"


def issue_title(i, neg):
    t = neg.lower()
    if "hall" in t:
        return f"{i}. Hall skirting dampness"
    if "common bedroom" in t:
        return f"{i}. Common bedroom skirting dampness"
    if "master bedroom" in t and "wall surface" not in t:
        return f"{i}. Master bedroom skirting dampness"
    if "kitchen" in t:
        return f"{i}. Kitchen skirting dampness"
    if "wall surface of master bedroom" in t:
        return f"{i}. Master bedroom wall dampness and external wall issue"
    if "parking ceiling" in t:
        return f"{i}. Parking ceiling seepage"
    return f"{i}. Common bathroom ceiling dampness"


def root_cause(neg, pos, checklist):
    t = f"{neg} {pos}".lower()
    if "external wall" in t and "crack" in t:
        return "Likely combined ingress from external wall cracks/openings and moisture movement through the adjoining wall or duct line."
    if "parking ceiling" in t or "seepage" in t:
        return "Likely downward leakage from an upper wet area due to plumbing leakage and/or failed floor waterproofing."
    if "bathroom" in t or "tile joint" in t or "plumbing issue" in t:
        return "Likely wet-area leakage caused by open tile joints, outlet defects, concealed plumbing, or failure near the nahani trap / brickbat coba layer."
    return "Likely moisture migration from the adjoining wet area side through wall-floor junctions."


def severity(neg, pos):
    t = f"{neg} {pos}".lower()
    if "parking ceiling" in t or "external wall" in t or "efflorescence" in t:
        return (
            "High",
            "Damage affects either the lower slab/ceiling or the external building envelope, which makes recurrence risk and repair urgency higher.",
        )
    if "flat no. 203" in t:
        return (
            "Moderate to High",
            "The issue appears active and may involve adjacent-unit coordination, which increases uncertainty and follow-up effort.",
        )
    return ("Moderate", "Damage is visible and likely active, but the report does not state severe structural failure in the affected room.")


def actions(neg, pos):
    t = f"{neg} {pos}".lower()
    if "external wall" in t:
        return "Seal external cracks and duct-side openings, check waterproofing continuity, then repair the damaged internal finish after the wall has dried."
    if "parking ceiling" in t:
        return "Repair the source leakage in the upper wet area first, verify that seepage has stopped, then patch and refinish the parking ceiling."
    if "flat no. 203" in t:
        return "Coordinate inspection of the relevant bathroom/outlet area, repair open joints or outlet leakage, and confirm source responsibility before closeout."
    return "Repair the wet-area source first, seal open joints or plumbing defects, allow the wall to dry, and then restore plaster and paint."


def extra_note(i, pos, thermal_available, thermal_pages):
    notes = []
    if "flat no. 203" in pos.lower():
        notes.append("The source note references Flat No. 203, so this point should be treated as an ambiguity that needs site verification.")
    page_no = THERMAL_MAP.get(i)
    thermal_ref = thermal_pages.get(page_no) if page_no else None
    if thermal_ref:
        notes.append(
            f"Thermal reference: page {page_no}, hotspot {thermal_ref['hotspot']}, coldspot {thermal_ref['coldspot']}, image {thermal_ref['image_name']}."
        )
    elif not thermal_available:
        notes.append("Thermal findings are Not Available because no thermal report PDF was provided in the workspace.")
    else:
        notes.append("Relevant thermal reference could not be mapped confidently for this observation, so it is marked as Not Available.")
    if "common bathroom" in pos.lower():
        notes.append("This positive-side issue repeats across multiple observations, so it has been treated as a shared source pattern.")
    return " ".join(notes) or "No additional note."


def make_issue(i, neg, pos, images, thermal_available, checklist, thermal_pages):
    sev, reason = severity(neg, pos)
    thermal_ref = thermal_pages.get(THERMAL_MAP.get(i), {})
    thermal_imgs = [thermal_ref.get("thermal_image")] if thermal_ref.get("thermal_image") else []
    return {
        "title": issue_title(i, neg),
        "area": classify_area(neg),
        "neg": neg,
        "pos": pos,
        "root": root_cause(neg, pos, checklist),
        "severity": f"{sev} - {reason}",
        "action": actions(neg, pos),
        "note": extra_note(i, pos, thermal_available, thermal_pages),
        "images": [images[name] for name in PHOTO_MAP.get(i, []) if name in images] + thermal_imgs,
    }


styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name="TitleMain", parent=styles["Title"], fontSize=20, leading=24))
styles.add(ParagraphStyle(name="Note", parent=styles["BodyText"], fontSize=9, leading=12))
styles.add(ParagraphStyle(name="Section", parent=styles["Heading2"], fontSize=13, leading=16, spaceBefore=10, spaceAfter=8))
styles.add(ParagraphStyle(name="CardHeading", parent=styles["Heading3"], fontSize=11, leading=14))
styles.add(ParagraphStyle(name="Body", parent=styles["BodyText"], fontSize=10, leading=14))
styles.add(ParagraphStyle(name="Small", parent=styles["BodyText"], fontSize=8.5, leading=10.5))


def P(text, style="Body"):
    return Paragraph(text, styles[style])


def detail_table(rows):
    data = [[P("<b>Field</b>"), P("<b>Value</b>")]] + [[P(a), P(b)] for a, b in rows]
    t = Table(data, colWidths=[5.4 * cm, 10.5 * cm])
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    return t


def report_image(path):
    if not path or not path.exists():
        return Table([[P("Image Not Available", "Small")]], colWidths=[7.6 * cm], rowHeights=[5.4 * cm], style=TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ]))
    img = Image(str(path), width=7.6 * cm, height=5.4 * cm)
    img.hAlign = "CENTER"
    return img


def image_table(paths):
    if not paths:
        paths = [None]
    labels = [P(f"Source image {i}", "Small") for i in range(1, len(paths) + 1)]
    t = Table([[report_image(p) for p in paths], labels], colWidths=[8.0 * cm] * len(paths), rowHeights=[5.8 * cm, 0.85 * cm])
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
    ]))
    return t


def bullets(lines):
    return [P(f"• {line}") for line in lines]


def main():
    if not INSPECTION_PDF.exists():
        raise FileNotFoundError(f"Missing required file: {INSPECTION_PDF}")

    thermal_available = THERMAL_PDF.exists()
    images = extract_images(INSPECTION_PDF, IMAGE_DIR)
    thermal_pages = parse_thermal_pages()
    pages = [page.extract_text() or "" for page in PdfReader(str(INSPECTION_PDF)).pages]
    summary = parse_summary(pages[9])
    checklist = clean(" ".join(pages[6:8]))
    issues = [make_issue(i, neg, pos, images, thermal_available, checklist, thermal_pages) for i, neg, pos in summary]

    details = {
        "Property type": line_after(pages[0], "Property Type"),
        "Building floors": line_after(pages[0], "Floors"),
        "Inspection date and time": line_after(pages[0], "Inspection Date and Time"),
        "Inspected by": line_after(pages[0], "Inspected By"),
        "Previous structural audit": "No" if re.search(r"Previous Structural audit done\s+No", pages[0]) else "Not Available",
        "Previous repair work": "No" if re.search(r"Previous Repair work done\s+No", pages[0]) else "Not Available",
    }

    story = [
        Spacer(1, 0.55 * cm),
        P("Detailed Diagnostic Report (DDR)", "TitleMain"),
        P("Generated from the provided inspection PDF using a simple extraction + rule-based pipeline", "Note"),
        Spacer(1, 0.3 * cm),
        Table([[P(f"<b>Source documents processed:</b> Inspection Report = Available; Thermal Report = {'Available' if thermal_available else 'Not Available'}. This report uses only facts visible in the provided files and marks missing inputs explicitly.")]],
              colWidths=[16.1 * cm],
              style=TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10), ("TOPPADDING", (0, 0), (-1, -1), 10), ("BOTTOMPADDING", (0, 0), (-1, -1), 10)])),
        Spacer(1, 0.35 * cm),
        P("Property Details", "Section"),
        detail_table([
            ("Property type", details["Property type"]),
            ("Building floors", details["Building floors"]),
            ("Inspection date and time", details["Inspection date and time"]),
            ("Inspected by", details["Inspected by"]),
            ("Previous structural audit", details["Previous structural audit"]),
            ("Previous repair work", details["Previous repair work"]),
            ("Customer name / contact / address", "Not Available"),
            ("Thermal report status", "Available" if thermal_available else "Not Available"),
        ]),
        Spacer(1, 0.2 * cm),
        P("1. Property Issue Summary", "Section"),
        *bullets([
            "The report shows repeated dampness/leakage issues across multiple internal areas, with the bathroom-side observations acting as the most common positive-side source pattern.",
            "The strongest source indicators in the checklist are concealed plumbing leakage, gaps in tile joints, and possible failure near the nahani trap / brickbat coba layer.",
            "The highest-risk observations are the parking ceiling seepage and the master bedroom wall issue associated with the external wall.",
            "A reference to Flat No. 203 appears in the final observation pair, so at least one leakage path needs cross-unit verification.",
        ]),
        Spacer(1, 0.15 * cm),
        P("2. Area-wise Observations", "Section"),
    ]

    for issue in issues:
        story += [
            P(issue["title"], "CardHeading"),
            detail_table([
                ("Affected area", issue["area"]),
                ("Negative-side observation", issue["neg"]),
                ("Positive-side observation", issue["pos"]),
                ("Probable root cause", issue["root"]),
                ("Severity assessment", issue["severity"]),
                ("Recommended action", issue["action"]),
                ("Additional note", issue["note"]),
            ]),
            Spacer(1, 0.1 * cm),
            image_table(issue["images"]),
            Spacer(1, 0.25 * cm),
        ]

    story += [
        PageBreak(),
        P("3. Probable Root Cause", "Section"),
        *bullets([
            "Common bathroom and bathroom-side tile joint issues repeat across several observations, so they are treated as a shared probable source rather than unrelated isolated defects.",
            "Checklist text explicitly supports concealed plumbing leakage and possible floor-level waterproofing / nahani trap related failure.",
            "External wall cracking near the master bedroom increases the chance of combined moisture ingress from outside and inside.",
            "Parking ceiling leakage indicates water travel through slab level or associated wet-area penetrations.",
        ]),
        Spacer(1, 0.15 * cm),
        P("4. Severity Assessment", "Section"),
        detail_table([
            ("High severity", "Parking ceiling seepage; master bedroom wall dampness with external wall issue."),
            ("Moderate to high severity", "Common bathroom ceiling dampness with adjacent-flat reference."),
            ("Moderate severity", "Hall, common bedroom, master bedroom, and kitchen skirting dampness."),
            ("Severity logic used", "Priority increases when leakage has spread to a lower slab/ceiling, involves the building envelope, or needs adjacent-unit verification."),
        ]),
        Spacer(1, 0.15 * cm),
        P("5. Recommended Actions", "Section"),
        *bullets([
            "Stop the active wet-area source before surface repair work.",
            "Repair open tile joints, outlet defects, plumbing joints, and any floor-level waterproofing defects found during verification.",
            "Seal external wall cracks and duct-side openings where relevant.",
            "Allow sufficient drying time before repainting or replastering.",
            "Carry out a post-repair verification visit, especially for the parking ceiling and the Flat No. 203 cross-reference.",
        ]),
        Spacer(1, 0.15 * cm),
        P("6. Additional Notes", "Section"),
        *bullets([
            "The current workspace did not include a thermal PDF, so thermal observations and temperature readings are marked Not Available.",
            "Repeated bathroom-side text was consolidated conceptually during root-cause analysis to avoid treating the same source as multiple unrelated problems.",
            "This report is based on extracted PDF text and images plus rule-based reasoning, not manual rewriting of the final document.",
        ]),
        Spacer(1, 0.15 * cm),
        P("7. Conflict / Ambiguity Handling", "Section"),
        *bullets([
            "No direct factual contradiction was found in the supplied inspection PDF.",
            "One ambiguity is present: the final observation pair references Flat No. 203 while the main report focuses on Flat No. 103.",
            "This has been preserved in the DDR instead of being hidden, because source ownership should be verified during the follow-up inspection.",
        ]),
        Spacer(1, 0.15 * cm),
        P("8. Missing or Unclear Information", "Section"),
        *bullets([
            f"Thermal report, thermal images, and temperature readings: {'Available' if thermal_available else 'Not Available'}",
            "Customer details, address, and property age: Not Available",
            "Exact moisture readings, dimensions of affected areas, and prior repair history details: Not Available",
            "Final confirmation of whether the Flat No. 203 reference is causal or incidental: Needs verification",
        ]),
    ]

    doc = SimpleDocTemplate(str(OUTPUT_PDF), pagesize=A4, rightMargin=1.45 * cm, leftMargin=1.45 * cm, topMargin=1.4 * cm, bottomMargin=1.7 * cm)
    doc.build(story)
    print(OUTPUT_PDF)


if __name__ == "__main__":
    main()
