import io
import json
import base64
from typing import Dict, Any, List
from backend.utils.logger import logger
from backend.models.schemas import ReportGenerateRequest

# Attempt to import ReportLab
try:
    from reportlab.lib.pagesizes import letter
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib import colors
    from reportlab.pdfgen import canvas
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False
    logger.warning("ReportLab library not found. PDF generation will run in plaintext fallback mode.")

class NumberedCanvas(canvas.Canvas):
    """
    Canvas to handle two-pass page numbering for PDF reports.
    """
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
            self.draw_page_number(num_pages)
            super().showPage()
        super().save()

    def draw_page_number(self, page_count):
        self.saveState()
        self.setFont("Helvetica", 9)
        self.setFillColor(colors.HexColor("#64748b"))
        # Header
        self.drawString(36, 756, "AI Code Review Agent - Professional Analysis Report")
        self.setStrokeColor(colors.HexColor("#e2e8f0"))
        self.setLineWidth(0.5)
        self.line(36, 748, 576, 748)
        
        # Footer
        page_text = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(576, 36, page_text)
        self.drawString(36, 36, "CONFIDENTIAL - Internal Code Review Summary")
        self.line(36, 48, 576, 48)
        self.restoreState()


class ReportService:
    def __init__(self):
        pass

    def export_json(self, req: ReportGenerateRequest) -> str:
        """
        Export report as formatted JSON.
        """
        return req.model_dump_json(indent=2)

    def export_markdown(self, req: ReportGenerateRequest) -> str:
        """
        Export report as a structured Markdown document.
        """
        md = []
        md.append(f"# AI Code Review & Audit Analysis Report")
        md.append(f"")
        md.append(f"## Executive Summary")
        md.append(req.executive_summary)
        md.append(f"")
        md.append(f"## Project Metrics")
        md.append(f"| Metric | Value |")
        md.append(f"| :--- | :--- |")
        md.append(f"| **Overall Quality Score** | {req.project_metrics.project_score}/100 |")
        md.append(f"| **Security Score** | {req.project_metrics.security_score}/100 |")
        md.append(f"| **Performance Score** | {req.project_metrics.performance_score}/100 |")
        md.append(f"| **Maintainability Score** | {req.project_metrics.maintainability_score}/100 |")
        md.append(f"| **Total Files Scanned** | {req.project_metrics.total_files} |")
        md.append(f"| **Total Lines of Code** | {req.project_metrics.total_lines} |")
        md.append(f"")
        md.append(f"## Severity Counts")
        md.append(f"| Severity Level | Count |")
        md.append(f"| :--- | :--- |")
        md.append(f"| <span style='color:red'>Critical</span> | {req.severity_counts.critical} |")
        md.append(f"| <span style='color:orange'>High</span> | {req.severity_counts.high} |")
        md.append(f"| <span style='color:yellow'>Medium</span> | {req.severity_counts.medium} |")
        md.append(f"| <span style='color:blue'>Low</span> | {req.severity_counts.low} |")
        md.append(f"")
        md.append(f"## Key Findings")
        for finding in req.findings:
            md.append(f"- {finding}")
        md.append(f"")
        md.append(f"## Recommendations")
        for rec in req.recommendations:
            md.append(f"- {rec}")
        md.append(f"")
        if req.rewritten_code_samples:
            md.append(f"## Rewritten Code Samples")
            for file_path, code in req.rewritten_code_samples.items():
                md.append(f"### File: `{file_path}`")
                md.append(f"```python\n{code}\n```")
                md.append(f"")
        return "\n".join(md)

    def export_html(self, req: ReportGenerateRequest) -> str:
        """
        Export report as a beautiful SaaS-themed responsive HTML page.
        """
        # Formulate list lists
        findings_li = "".join(f"<li>{f}</li>" for f in req.findings)
        recs_li = "".join(f"<li>{r}</li>" for r in req.recommendations)
        
        code_sections = ""
        if req.rewritten_code_samples:
            for file_path, code in req.rewritten_code_samples.items():
                code_sections += f"""
                <div class="code-box">
                    <div class="code-header">{file_path}</div>
                    <pre><code>{self._escape_html(code)}</code></pre>
                </div>
                """
        
        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=initial-scale=1.0">
    <title>AI Code Audit & Review Report</title>
    <style>
        :root {{
            --bg-color: #0b0f19;
            --card-bg: #141b2d;
            --text-color: #f1f5f9;
            --text-muted: #94a3b8;
            --primary: #6366f1;
            --border: rgba(255,255,255,0.08);
            --critical: #ef4444;
            --high: #f97316;
            --medium: #eab308;
            --low: #3b82f6;
        }}
        body {{
            background-color: var(--bg-color);
            color: var(--text-color);
            font-family: 'Inter', -apple-system, sans-serif;
            margin: 0;
            padding: 40px 20px;
            display: flex;
            justify-content: center;
        }}
        .container {{
            max-width: 900px;
            width: 100%;
        }}
        header {{
            text-align: center;
            margin-bottom: 40px;
        }}
        h1 {{
            font-size: 2.5rem;
            background: linear-gradient(135deg, #a5b4fc, #6366f1);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            margin-bottom: 10px;
        }}
        .summary-card {{
            background-color: var(--card-bg);
            border: 1px solid var(--border);
            border-radius: 12px;
            padding: 24px;
            margin-bottom: 24px;
            box-shadow: 0 4px 20px rgba(0,0,0,0.3);
        }}
        h2 {{
            border-bottom: 1px solid var(--border);
            padding-bottom: 8px;
            color: #a5b4fc;
            font-size: 1.5rem;
        }}
        .grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin-bottom: 24px;
        }}
        .metric-card {{
            background: rgba(255,255,255,0.03);
            border: 1px solid var(--border);
            border-radius: 8px;
            padding: 16px;
            text-align: center;
        }}
        .metric-card .val {{
            font-size: 2rem;
            font-weight: 700;
            color: var(--primary);
            margin-top: 8px;
        }}
        .severity-table, .metrics-table {{
            width: 100%;
            border-collapse: collapse;
            margin-bottom: 24px;
        }}
        .severity-table th, .severity-table td, .metrics-table th, .metrics-table td {{
            padding: 12px;
            border-bottom: 1px solid var(--border);
            text-align: left;
        }}
        .severity-critical {{ color: var(--critical); font-weight: bold; }}
        .severity-high {{ color: var(--high); font-weight: bold; }}
        .severity-medium {{ color: var(--medium); font-weight: bold; }}
        .severity-low {{ color: var(--low); font-weight: bold; }}
        ul {{
            padding-left: 20px;
        }}
        li {{
            margin-bottom: 10px;
            line-height: 1.6;
        }}
        .code-box {{
            background: #090d16;
            border: 1px solid var(--border);
            border-radius: 8px;
            margin-bottom: 20px;
            overflow: hidden;
        }}
        .code-header {{
            background: #111827;
            padding: 10px 16px;
            font-family: monospace;
            font-size: 0.9rem;
            color: var(--text-muted);
            border-bottom: 1px solid var(--border);
        }}
        pre {{
            margin: 0;
            padding: 16px;
            overflow-x: auto;
        }}
        code {{
            font-family: 'Courier New', Courier, monospace;
            font-size: 0.95rem;
            color: #e2e8f0;
        }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>AI Code Quality Review Report</h1>
            <p style="color: var(--text-muted);">Consolidated static audit & optimization analytics</p>
        </header>

        <div class="summary-card">
            <h2>Executive Summary</h2>
            <p style="line-height: 1.6;">{req.executive_summary}</p>
        </div>

        <div class="grid">
            <div class="metric-card">
                <div>Quality Score</div>
                <div class="val">{req.project_metrics.project_score}/100</div>
            </div>
            <div class="metric-card">
                <div>Security Score</div>
                <div class="val">{req.project_metrics.security_score}/100</div>
            </div>
            <div class="metric-card">
                <div>Performance Score</div>
                <div class="val">{req.project_metrics.performance_score}/100</div>
            </div>
            <div class="metric-card">
                <div>Maintainability Score</div>
                <div class="val">{req.project_metrics.maintainability_score}/100</div>
            </div>
        </div>

        <div class="summary-card">
            <h2>Severity Breakdown</h2>
            <table class="severity-table">
                <thead>
                    <tr><th>Severity</th><th>Issue Count</th></tr>
                </thead>
                <tbody>
                    <tr><td class="severity-critical">Critical</td><td>{req.severity_counts.critical}</td></tr>
                    <tr><td class="severity-high">High</td><td>{req.severity_counts.high}</td></tr>
                    <tr><td class="severity-medium">Medium</td><td>{req.severity_counts.medium}</td></tr>
                    <tr><td class="severity-low">Low</td><td>{req.severity_counts.low}</td></tr>
                </tbody>
            </table>
        </div>

        <div class="summary-card">
            <h2>Key Findings</h2>
            <ul>{findings_li}</ul>
        </div>

        <div class="summary-card">
            <h2>Recommendations</h2>
            <ul>{recs_li}</ul>
        </div>

        {f'<div class="summary-card"><h2>Suggested Refactorings</h2>{code_sections}</div>' if code_sections else ''}
    </div>
</body>
</html>
"""
        return html

    def export_pdf(self, req: ReportGenerateRequest) -> bytes:
        """
        Export report as a formatted PDF, returned as binary bytes.
        """
        if not REPORTLAB_AVAILABLE:
            logger.warning("ReportLab is not installed. Falling back to plain text PDF synthesis.")
            return self._export_plaintext_pdf(req)

        try:
            buffer = io.BytesIO()
            # letter width is 612pt, height is 792pt.
            # Using 36pt margins.
            doc = SimpleDocTemplate(
                buffer,
                pagesize=letter,
                leftMargin=36,
                rightMargin=36,
                topMargin=54,
                bottomMargin=54
            )

            styles = getSampleStyleSheet()
            
            # Custom ParagraphStyles
            title_style = ParagraphStyle(
                'ReportTitle',
                parent=styles['Heading1'],
                fontName='Helvetica-Bold',
                fontSize=24,
                leading=28,
                textColor=colors.HexColor("#1e3a8a"),
                spaceAfter=15
            )
            
            h1_style = ParagraphStyle(
                'SectionHeader',
                parent=styles['Heading2'],
                fontName='Helvetica-Bold',
                fontSize=14,
                leading=18,
                textColor=colors.HexColor("#1e293b"),
                spaceBefore=12,
                spaceAfter=6,
                keepWithNext=True
            )
            
            body_style = ParagraphStyle(
                'ReportBody',
                parent=styles['BodyText'],
                fontName='Helvetica',
                fontSize=10,
                leading=14,
                textColor=colors.HexColor("#334155"),
                spaceAfter=8
            )

            code_style = ParagraphStyle(
                'CodeSnippet',
                fontName='Courier',
                fontSize=8.5,
                leading=11,
                textColor=colors.HexColor("#0f172a"),
                spaceAfter=4
            )

            story = []

            # Document Title
            story.append(Paragraph("AI Code Audit & Analysis Report", title_style))
            story.append(Spacer(1, 10))

            # 1. Executive Summary
            story.append(Paragraph("Executive Summary", h1_style))
            story.append(Paragraph(req.executive_summary, body_style))
            story.append(Spacer(1, 10))

            # 2. Project Metrics Table
            story.append(Paragraph("Project Metrics & Health Scores", h1_style))
            
            metrics_data = [
                [Paragraph("<b>Metric</b>", body_style), Paragraph("<b>Value</b>", body_style), Paragraph("<b>Severity</b>", body_style), Paragraph("<b>Count</b>", body_style)],
                [Paragraph("Overall Quality Score", body_style), Paragraph(f"{req.project_metrics.project_score}/100", body_style), Paragraph("<font color='#ef4444'><b>Critical</b></font>", body_style), Paragraph(str(req.severity_counts.critical), body_style)],
                [Paragraph("Security Score", body_style), Paragraph(f"{req.project_metrics.security_score}/100", body_style), Paragraph("<font color='#f97316'><b>High</b></font>", body_style), Paragraph(str(req.severity_counts.high), body_style)],
                [Paragraph("Performance Score", body_style), Paragraph(f"{req.project_metrics.performance_score}/100", body_style), Paragraph("<font color='#eab308'><b>Medium</b></font>", body_style), Paragraph(str(req.severity_counts.medium), body_style)],
                [Paragraph("Maintainability Score", body_style), Paragraph(f"{req.project_metrics.maintainability_score}/100", body_style), Paragraph("<font color='#3b82f6'><b>Low</b></font>", body_style), Paragraph(str(req.severity_counts.low), body_style)],
                [Paragraph("Total Files Scanned", body_style), Paragraph(str(req.project_metrics.total_files), body_style), Paragraph("Total Lines of Code", body_style), Paragraph(str(req.project_metrics.total_lines), body_style)]
            ]

            # Column widths must sum to 540pt (612 - 72)
            col_widths = [160, 110, 160, 110]
            metrics_table = Table(metrics_data, colWidths=col_widths)
            metrics_table.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#f1f5f9")),
                ('ALIGN', (0,0), (-1,-1), 'LEFT'),
                ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
                ('BOTTOMPADDING', (0,0), (-1,0), 6),
                ('TOPPADDING', (0,0), (-1,0), 6),
                ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#cbd5e1")),
                ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor("#e2e8f0")),
            ]))
            story.append(metrics_table)
            story.append(Spacer(1, 15))

            # 3. Findings
            story.append(Paragraph("Key Findings", h1_style))
            for f in req.findings:
                story.append(Paragraph(f"• {f}", body_style))
            story.append(Spacer(1, 10))

            # 4. Recommendations
            story.append(Paragraph("Recommendations", h1_style))
            for r in req.recommendations:
                story.append(Paragraph(f"• {r}", body_style))
            story.append(Spacer(1, 15))

            # 5. Rewritten Code Blocks
            if req.rewritten_code_samples:
                story.append(Paragraph("Suggested Refactorings & Improved Code", h1_style))
                for filepath, code in req.rewritten_code_samples.items():
                    code_elements = [
                        Paragraph(f"<b>File: {filepath}</b>", body_style),
                        Spacer(1, 4)
                    ]
                    
                    # Split code lines for safe rendering
                    code_lines = code.splitlines()
                    for line in code_lines:
                        # Escape tags inside Paragraphs
                        escaped_line = line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                        # Retain spacing using non-breaking spaces
                        escaped_line = escaped_line.replace(" ", "&nbsp;")
                        code_elements.append(Paragraph(escaped_line, code_style))
                    
                    # Wrap snippet inside a styled single-cell Table to give a bordered container
                    snippet_table = Table([[code_elements]], colWidths=[540])
                    snippet_table.setStyle(TableStyle([
                        ('BACKGROUND', (0,0), (0,0), colors.HexColor("#f8fafc")),
                        ('BOX', (0,0), (0,0), 1, colors.HexColor("#cbd5e1")),
                        ('PADDING', (0,0), (0,0), 8),
                    ]))
                    story.append(KeepTogether([snippet_table, Spacer(1, 12)]))

            # Build document
            doc.build(story, canvasmaker=NumberedCanvas)
            return buffer.getvalue()

        except Exception as e:
            logger.error(f"Failed to generate ReportLab PDF: {e}", exc_info=True)
            # Fall back to text PDF
            return self._export_plaintext_pdf(req)

    def _export_plaintext_pdf(self, req: ReportGenerateRequest) -> bytes:
        """
        Plain text PDF generator fallback using ReportLab basic canvas if the template flowable layout errors out.
        """
        buffer = io.BytesIO()
        p = canvas.Canvas(buffer, pagesize=letter)
        
        # Simple line drawing
        y = 750
        p.drawString(100, y, "AI Code Review Report (Plain Text Fallback)")
        y -= 30
        p.drawString(100, y, f"Executive Summary: {req.executive_summary[:80]}...")
        y -= 20
        p.drawString(100, y, f"Project Score: {req.project_metrics.project_score}/100")
        y -= 20
        p.drawString(100, y, f"Critical: {req.severity_counts.critical} | High: {req.severity_counts.high}")
        y -= 20
        p.drawString(100, y, f"Recommendations count: {len(req.recommendations)}")
        p.showPage()
        p.save()
        return buffer.getvalue()

    def _escape_html(self, text: str) -> str:
        """
        Escapes simple HTML special characters.
        """
        return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;").replace("'", "&#x27;")

# Global instance
report_service = ReportService()

