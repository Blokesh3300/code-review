import base64
from fastapi import APIRouter, HTTPException
from backend.models.schemas import ReportGenerateRequest, ReportGenerateResponse
from backend.services.report_service import report_service
from backend.utils.logger import logger

router = APIRouter(prefix="/api/report", tags=["Report Generation"])

@router.post("/generate", response_model=ReportGenerateResponse)
async def generate_report(request: ReportGenerateRequest):
    """
    Consolidates audit results, severities, recommendations, and metrics,
    exporting them into PDF (Base64), Markdown, HTML, or JSON.
    """
    fmt = request.export_format.lower().strip()
    logger.info(f"Received report generation request for format: {fmt}")

    try:
        if fmt == "json":
            content = report_service.export_json(request)
            return ReportGenerateResponse(success=True, format="json", content=content)
            
        elif fmt == "markdown":
            content = report_service.export_markdown(request)
            return ReportGenerateResponse(success=True, format="markdown", content=content)
            
        elif fmt == "html":
            content = report_service.export_html(request)
            return ReportGenerateResponse(success=True, format="html", content=content)
            
        elif fmt == "pdf":
            pdf_bytes = report_service.export_pdf(request)
            pdf_b64 = base64.b64encode(pdf_bytes).decode("utf-8")
            return ReportGenerateResponse(success=True, format="pdf", pdf_base64=pdf_b64)
            
        else:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported export format '{fmt}'. Supported: json, markdown, html, pdf."
            )
            
    except HTTPException as he:
        raise he
    except Exception as e:
        logger.error(f"Failed to generate report for format {fmt}: {e}", exc_info=True)
        return ReportGenerateResponse(
            success=False,
            format=fmt,
            error=f"Report generation failed: {str(e)}"
        )
