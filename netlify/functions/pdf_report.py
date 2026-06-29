import base64
import io
import json
from datetime import datetime, date
from celestial_math import calculate_geocentric_longitudes, calculate_numerology, ZODIAC_SIGNS

from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.pdfgen import canvas

class NumberedCanvas(canvas.Canvas):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count):
        self.saveState()
        if self._pageNumber > 1:
            self.setFont("Helvetica", 8)
            self.setFillColor(colors.HexColor("#9D8FBF"))
            self.drawString(54, 750, "DESTINY X — COSMIC COMPENDIUM REPORT")
            self.setStrokeColor(colors.HexColor("#2E1F5E"))
            self.setLineWidth(0.5)
            self.line(54, 742, 558, 742)
            self.line(54, 55, 558, 55)
            self.drawString(54, 42, "CONFIDENTIAL · PERSONAL COSMIC BLUEPRINT")
            self.drawRightString(558, 42, f"Page {self._pageNumber} of {page_count}")
        self.restoreState()

def handler(event, context):
    try:
        query = event.get("queryStringParameters") or {}
        name = query.get("name", "Seeker")
        dob = query.get("dob", "2000-01-01")
        tob = query.get("tob", "12:00")
        pob = query.get("pob", "Earth")

        try:
            birth_date = datetime.strptime(dob, "%Y-%m-%d").date()
        except Exception:
            birth_date = date.today()
            
        longitudes = calculate_geocentric_longitudes(birth_date)
        nums = calculate_numerology(name, dob)
        sun_sign = ZODIAC_SIGNS[int(longitudes["Sun"] // 30)]
        moon_sign = ZODIAC_SIGNS[int(longitudes["Moon"] // 30)]

        pdf_buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            pdf_buffer,
            pagesize=letter,
            rightMargin=54,
            leftMargin=54,
            topMargin=80,
            bottomMargin=80
        )
        
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "CoverTitle",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=32,
            textColor=colors.HexColor("#F59E0B"),
            leading=38,
            alignment=1,
            spaceAfter=15
        )
        
        subtitle_style = ParagraphStyle(
            "CoverSubtitle",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=14,
            textColor=colors.HexColor("#E2E0FF"),
            leading=18,
            alignment=1,
            spaceAfter=30
        )
        
        heading_style = ParagraphStyle(
            "SectionHeading",
            parent=styles["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=18,
            textColor=colors.HexColor("#7C3AED"),
            leading=22,
            spaceBefore=15,
            spaceAfter=10,
            keepWithNext=True
        )
        
        body_style = ParagraphStyle(
            "ReportBody",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=10,
            textColor=colors.HexColor("#110D2A"),
            leading=14,
            spaceAfter=8
        )

        cell_style = ParagraphStyle(
            "TableCell",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=9,
            textColor=colors.HexColor("#110D2A"),
            leading=12
        )
        
        story = []

        # Cover Page
        story.append(Spacer(1, 150))
        story.append(Paragraph("DESTINY X", title_style))
        story.append(Paragraph("✦ BEYOND THE HORIZON ✦", subtitle_style))
        story.append(Spacer(1, 40))
        
        meta_text = (
            f"<font color='#7C3AED'><b>Name:</b></font> {name}<br/>"
            f"<font color='#7C3AED'><b>Birth Details:</b></font> {dob} at {tob} ({pob})<br/>"
            f"<font color='#7C3AED'><b>Generated:</b></font> {datetime.now().strftime('%B %d, %Y')}<br/>"
        )
        story.append(Paragraph(meta_text, ParagraphStyle("CoverMeta", parent=body_style, fontSize=11, leading=16, alignment=1)))
        story.append(PageBreak())

        # Page 2: Astrology
        story.append(Paragraph("I. Astrological Blueprint & Grahas", heading_style))
        story.append(Paragraph(
            f"At the moment of your birth, the Eastern horizon was rising under the planetary alignment. "
            f"Your geocentric cosmic placements map your spiritual Sun in <b>{sun_sign}</b> and Moon in <b>{moon_sign}</b>. "
            f"This solar-lunar convergence governs your core drive and your emotional processing centers.",
            body_style
        ))
        story.append(Spacer(1, 10))
        
        table_data = [[
            Paragraph("<b>Planet</b>", cell_style),
            Paragraph("<b>Zodiac Sign</b>", cell_style),
            Paragraph("<b>Degree</b>", cell_style)
        ]]
        for planet, long_val in longitudes.items():
            sign_idx = int(long_val // 30)
            deg = long_val % 30
            deg_str = f"{int(deg)}° {int((deg - int(deg)) * 60)}'"
            table_data.append([
                Paragraph(planet, cell_style),
                Paragraph(ZODIAC_SIGNS[sign_idx], cell_style),
                Paragraph(deg_str, cell_style)
            ])
            
        t = Table(table_data, colWidths=[150, 150, 150])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#7C3AED")),
            ('TEXTCOLOR', (0,0), (-1,0), colors.white),
            ('ALIGN', (0,0), (-1,-1), 'LEFT'),
            ('BOTTOMPADDING', (0,0), (-1,0), 6),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#E2E0FF")),
            ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F5F3FF")])
        ]))
        story.append(t)
        story.append(PageBreak())

        # Page 3: Numerology
        story.append(Paragraph("II. Numerological Matrices", heading_style))
        story.append(Paragraph(
            "Numerology maps the vibration of your name and birth date. Each number resonates with unique cosmic keys.",
            body_style
        ))
        story.append(Spacer(1, 10))
        
        num_table = [
            [Paragraph("<b>Dimension</b>", cell_style), Paragraph("<b>Pythagorean Grid</b>", cell_style), Paragraph("<b>Chaldean Grid</b>", cell_style)],
            [Paragraph("<b>Life Path Number</b>", cell_style), Paragraph(str(nums["life_path"]), cell_style), Paragraph(str(nums["life_path"]), cell_style)],
            [Paragraph("<b>Birthday Number</b>", cell_style), Paragraph(str(nums["birthday_number"]), cell_style), Paragraph(str(nums["birthday_number"]), cell_style)],
            [Paragraph("<b>Expression Number</b>", cell_style), Paragraph(str(nums["pythagorean"]["expression"]), cell_style), Paragraph(str(nums["chaldean"]["expression"]), cell_style)],
            [Paragraph("<b>Soul Urge (Vowels)</b>", cell_style), Paragraph(str(nums["pythagorean"]["soul_urge"]), cell_style), Paragraph(str(nums["chaldean"]["soul_urge"]), cell_style)],
            [Paragraph("<b>Personality</b>", cell_style), Paragraph(str(nums["pythagorean"]["personality"]), cell_style), Paragraph(str(nums["chaldean"]["personality"]), cell_style)]
        ]
        
        t_num = Table(num_table, colWidths=[180, 135, 135])
        t_num.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#4338CA")),
            ('TEXTCOLOR', (0,0), (-1,0), colors.white),
            ('ALIGN', (0,0), (-1,-1), 'LEFT'),
            ('BOTTOMPADDING', (0,0), (-1,-1), 6),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#E2E0FF")),
            ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F5F3FF")])
        ]))
        story.append(t_num)
        story.append(Spacer(1, 20))
        
        story.append(Paragraph(f"<b>Your Life Path Number is {nums['life_path']}:</b>", ParagraphStyle("LPHeader", parent=body_style, fontName="Helvetica-Bold")))
        story.append(Paragraph(nums["life_path_desc"], body_style))
        story.append(PageBreak())

        # Page 4: Closing
        story.append(Paragraph("III. Cosmic Guidance & Destiny Blueprint", heading_style))
        story.append(Paragraph(
            f"Greetings Seeker {name}. Your full blueprint combines the fire of {sun_sign} and the mental depth of "
            f"{moon_sign} with the intellectual seekings of Life Path {nums['life_path']}. "
            f"You are built to pursue deep knowledge and integrate your findings into concrete structures.<br/><br/>"
            f"Use this book of wisdom to guide your decisions. Maintain connection with the elements, understand that retrograde cycles "
            f"are periods of introspection, and align your daily paths with the flow of the cosmos.",
            body_style
        ))
        
        doc.build(story, canvasmaker=NumberedCanvas)
        pdf_buffer.seek(0)
        
        pdf_base64 = base64.b64encode(pdf_buffer.getvalue()).decode("utf-8")
        
        return {
            "statusCode": 200,
            "headers": {
                "Content-Type": "application/pdf",
                "Content-Disposition": f"attachment; filename=destiny_x_{name}_blueprint.pdf",
                "Access-Control-Allow-Origin": "*"
            },
            "isBase64Encoded": True,
            "body": pdf_base64
        }
    except Exception as e:
        return {
            "statusCode": 500,
            "headers": {
                "Content-Type": "application/json",
                "Access-Control-Allow-Origin": "*"
            },
            "body": json.dumps({"detail": str(e)})
        }
