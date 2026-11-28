import os
import sys

# Ensure project root is in sys.path
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import io
from datetime import datetime
import pandas as pd
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

class CareerReportGenerator:
    """
    Generates professional, printable PDF and CSV reports for career recommendations,
    skill-gap analysis, and prioritized learning roadmaps.
    """
    def __init__(self, output_dir: str = "reports"):
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)
        self.styles = getSampleStyleSheet()
        self._init_custom_styles()

    def _init_custom_styles(self):
        self.styles.add(ParagraphStyle(
            name="ReportTitle",
            parent=self.styles["Heading1"],
            fontSize=20,
            leading=24,
            textColor=colors.HexColor("#1E3A8A"),
            spaceAfter=6
        ))
        self.styles.add(ParagraphStyle(
            name="ReportSubtitle",
            parent=self.styles["Normal"],
            fontSize=11,
            leading=14,
            textColor=colors.HexColor("#4B5563"),
            spaceAfter=15
        ))
        self.styles.add(ParagraphStyle(
            name="SectionHeading",
            parent=self.styles["Heading2"],
            fontSize=14,
            leading=18,
            textColor=colors.HexColor("#1F2937"),
            spaceBefore=12,
            spaceAfter=6
        ))
        self.styles.add(ParagraphStyle(
            name="CardText",
            parent=self.styles["Normal"],
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#374151")
        ))
        self.styles.add(ParagraphStyle(
            name="DisclaimerText",
            parent=self.styles["Normal"],
            fontSize=8,
            leading=11,
            textColor=colors.HexColor("#6B7280"),
            spaceBefore=15
        ))

    def generate_pdf(self, candidate_name: str, eval_result: dict, filename: str = "career_recommendation_report.pdf") -> str:
        """
        Builds a formatted PDF report with executive summary, skill gap matrix,
        and prioritized learning roadmap with free resource links.
        """
        file_path = os.path.join(self.output_dir, filename)
        doc = SimpleDocTemplate(file_path, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
        story = []

        # Header Title
        story.append(Paragraph("Meylo Technologies | Career Intelligence Platform", self.styles["ReportTitle"]))
        story.append(Paragraph(f"Personalized Career Readiness & Skill Roadmap Report — Generated {datetime.now().strftime('%d %B %Y')}", self.styles["ReportSubtitle"]))
        story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#3B82F6"), spaceAfter=12))

        # Candidate & Target Role Summary Card
        summary_data = [
            [
                Paragraph("<b>Candidate:</b> " + candidate_name, self.styles["CardText"]),
                Paragraph("<b>Target Role:</b> " + eval_result["target_role"], self.styles["CardText"])
            ],
            [
                Paragraph(f"<b>Skill Match Score:</b> <font color='#1E3A8A'><b>{eval_result['match_score_pct']}%</b></font>", self.styles["CardText"]),
                Paragraph(f"<b>Est. Study Time to Bridge Gap:</b> {eval_result['total_learning_hours']} Hours", self.styles["CardText"])
            ],
            [
                Paragraph(f"<b>Matched Skills ({eval_result['matched_count']}):</b> " + ", ".join([s['skill_name'] for s in eval_result['matched_skills']]), self.styles["CardText"]),
                Paragraph(f"<b>Missing Skills ({eval_result['missing_count']}):</b> " + ", ".join([s['skill_name'] for s in eval_result['missing_skills']]), self.styles["CardText"])
            ]
        ]
        summary_table = Table(summary_data, colWidths=[270, 270])
        summary_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F3F4F6")),
            ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('TOPPADDING', (0,0), (-1,-1), 6),
            ('BOTTOMPADDING', (0,0), (-1,-1), 6),
            ('LEFTPADDING', (0,0), (-1,-1), 8),
            ('RIGHTPADDING', (0,0), (-1,-1), 8),
        ]))
        story.append(summary_table)
        story.append(Spacer(1, 14))

        # Section: Prioritized Learning Roadmap
        story.append(Paragraph("Prioritized Learning Roadmap & Free Course Resources", self.styles["SectionHeading"]))
        
        roadmap_rows = [
            ["Priority", "Skill Name", "Market Demand", "Difficulty", "Est. Hours", "Curated Free Learning Resource"]
        ]

        for i, item in enumerate(eval_result["prioritized_roadmap"], 1):
            resources = item.get("free_resources", [])
            res_str = resources[0]["title"] if resources else "Official Documentation"
            
            roadmap_rows.append([
                str(i),
                item["skill_name"],
                f"{item['demand_pct']}%",
                item["difficulty"],
                f"{item['est_hours']} hrs",
                res_str
            ])

        roadmap_table = Table(roadmap_rows, colWidths=[45, 95, 80, 70, 60, 190])
        roadmap_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#1E3A8A")),
            ('TEXTCOLOR', (0,0), (-1,0), colors.white),
            ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
            ('FONTSIZE', (0,0), (-1,-1), 8),
            ('ALIGN', (0,0), (-1,-1), 'CENTER'),
            ('ALIGN', (1,1), (1,-1), 'LEFT'),
            ('ALIGN', (5,1), (5,-1), 'LEFT'),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#D1D5DB")),
            ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F9FAFB")]),
            ('TOPPADDING', (0,0), (-1,-1), 5),
            ('BOTTOMPADDING', (0,0), (-1,-1), 5),
        ]))
        story.append(roadmap_table)
        story.append(Spacer(1, 14))

        # Disclaimer
        disclaimer = (
            "<b>Disclaimer:</b> " + eval_result.get("disclaimer", "") +
            " Benchmarks computed from 25,000 Indian IT job postings. Free resources sourced from open educational providers."
        )
        story.append(Paragraph(disclaimer, self.styles["DisclaimerText"]))

        doc.build(story)
        print(f"PDF report successfully generated at: {file_path}")
        return file_path

    def generate_csv(self, eval_result: dict, filename: str = "career_recommendation.csv") -> str:
        """Exports the prioritized roadmap to a CSV file."""
        file_path = os.path.join(self.output_dir, filename)
        rows = []
        for i, item in enumerate(eval_result["prioritized_roadmap"], 1):
            res = item.get("free_resources", [{}])[0]
            rows.append({
                "Priority": i,
                "Target Role": eval_result["target_role"],
                "Missing Skill": item["skill_name"],
                "Category": item["category"],
                "Observed Market Demand (%)": item["demand_pct"],
                "Difficulty": item["difficulty"],
                "Estimated Learning Hours": item["est_hours"],
                "Free Resource Title": res.get("title", ""),
                "Free Resource URL": res.get("url", ""),
                "Provider": res.get("provider", "")
            })
        df = pd.DataFrame(rows)
        df.to_csv(file_path, index=False)
        return file_path

    def generate_placement_csv(self, placement_data: dict, filename: str = "placement_skill_demand_report.csv") -> str:
        """Exports placement officer skill demand report and openings with source links."""
        file_path = os.path.join(self.output_dir, filename)
        openings = placement_data.get("openings", [])
        if openings:
            df = pd.DataFrame(openings)
        else:
            df = pd.DataFrame(columns=["job_id", "job_title", "company_name", "location", "application_url"])
        df.to_csv(file_path, index=False)
        return file_path

if __name__ == "__main__":
    from analytics.recommendation_engine import CareerRecommendationEngine
    engine = CareerRecommendationEngine()
    res = engine.evaluate_skill_gap("Data Analyst", ["Python", "SQL", "Excel"], mode="core")
    reporter = CareerReportGenerator()
    pdf_path = reporter.generate_pdf("Ragu (Student)", res, "sample_career_report.pdf")
    csv_path = reporter.generate_csv(res, "sample_career_report.csv")
    print("Report outputs created:", pdf_path, csv_path)
