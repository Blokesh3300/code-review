import os
import uuid
import shutil
import re
import httpx
from typing import Optional
from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from backend.models.schemas import ZipAnalysisResponse, FolderNode, ProjectScores, GithubImportRequest
from backend.utils.zip_handler import safe_zip_extract, scan_project_directory, detect_language, get_project_files
from backend.utils.logger import logger
from backend.services.analysis_service import analysis_service
from backend.services.static_analysis_service import static_analysis_service
from backend.utils.db import get_db
from backend.routes.auth import get_current_user_optional
from backend.models.database import User, Project, UploadedFile, ProjectMetrics, ReviewReport

router = APIRouter(prefix="/api/upload", tags=["Upload"])

MAX_ZIP_UPLOAD_SIZE = 100 * 1024 * 1024  # 100MB

@router.post("/zip", response_model=ZipAnalysisResponse)
async def upload_zip_file(
    file: UploadFile = File(...),
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    # Handle direct script execution calls without FastAPI routing injection
    session_ctx = None
    if not isinstance(db, AsyncSession):
        from backend.utils.db import AsyncSessionLocal
        session_ctx = AsyncSessionLocal()
        db = session_ctx
        
    if not isinstance(current_user, User):
        current_user = None
        
    try:
        return await _upload_zip_file_impl(file, current_user, db)
    finally:
        if session_ctx:
            await session_ctx.close()

async def _upload_zip_file_impl(
    file: UploadFile,
    current_user: Optional[User],
    db: AsyncSession
):
    """
    Uploads a ZIP file up to 100MB, extracts it safely with Zip Slip checks,
    and returns code stats, quality scores, static findings, and hierarchical folder structure.
    """
    logger.info(f"Received ZIP upload request: {file.filename}")
    
    if not file.filename.endswith(".zip"):
        raise HTTPException(
            status_code=400, 
            detail="Only standard ZIP archive files are allowed."
        )
        
    session_id = uuid.uuid4().hex
    temp_zip_path = os.path.join("temp", f"{session_id}.zip")
    extract_dir = os.path.join("temp", f"extracted_{session_id}")
    
    os.makedirs("temp", exist_ok=True)
    
    # Write chunks and enforce 100MB limit
    total_bytes = 0
    try:
        with open(temp_zip_path, "wb") as buffer:
            while True:
                chunk = await file.read(1024 * 64)  # 64KB
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > MAX_ZIP_UPLOAD_SIZE:
                    raise HTTPException(
                        status_code=413,
                        detail="Uploaded ZIP file exceeds the maximum allowed limit of 100MB."
                    )
                buffer.write(chunk)
    except HTTPException:
        # Re-raise size limit exceptions
        if os.path.exists(temp_zip_path):
            os.remove(temp_zip_path)
        raise
    except Exception as e:
        logger.error(f"Error saving uploaded ZIP file: {e}")
        if os.path.exists(temp_zip_path):
            os.remove(temp_zip_path)
        raise HTTPException(
            status_code=500, 
            detail="An error occurred while writing upload stream to disk."
        )
        
    # Process extraction and scan directory metrics
    success_flag = False
    try:
        # Safe extraction
        safe_zip_extract(temp_zip_path, extract_dir)
        
        # Scan project files
        tree, total_files, total_lines, languages = scan_project_directory(extract_dir)
        
        # Run repository quality analysis
        quality_res = analysis_service.analyze_repository(extract_dir)
        
        # Run static analysis
        static_res = static_analysis_service.analyze_path(extract_dir)
 
        # Aggregate scores
        maint_score = quality_res.maintainability_score if quality_res.success else 85
        perf_score = quality_res.scalability_score if quality_res.success else 85
        
        static_findings = static_res.findings if static_res.success else []
        sec_deductions = 0
        for f in static_findings:
            if f.category.lower() == "security":
                if f.severity.lower() == "error":
                    sec_deductions += 15
                elif f.severity.lower() == "warning":
                    sec_deductions += 8
                else:
                    sec_deductions += 2
        security_score = max(0, 100 - sec_deductions)
        
        project_score = int((maint_score + perf_score + security_score) / 3)
 
        scores_payload = ProjectScores(
            project=project_score,
            security=security_score,
            performance=perf_score,
            maintainability=maint_score
        )
 
        success_flag = True

        # Create and persist Project record
        project_name = file.filename or "uploaded_project"
        new_project = Project(
            name=project_name,
            user_id=current_user.id if current_user else None,
            workspace_path=extract_dir.replace("\\", "/")
        )
        db.add(new_project)
        await db.flush()  # generates new_project.id
        
        # Save UploadedFiles
        project_files = get_project_files(extract_dir)
        for filepath in project_files:
            rel_path = os.path.relpath(filepath, extract_dir).replace("\\", "/")
            fsize = os.path.getsize(filepath)
            lang = detect_language(filepath)
            
            uploaded_file_record = UploadedFile(
                project_id=new_project.id,
                filename=os.path.basename(filepath),
                file_path=rel_path,
                file_size=fsize,
                language=lang if lang != "binary" else None
            )
            db.add(uploaded_file_record)
            
        # Count issues for metrics
        crit_count = 0
        high_count = 0
        med_count = 0
        low_count = 0
        for f in static_findings:
            sev = f.severity.lower()
            if sev == "error":
                crit_count += 1
            elif sev == "warning":
                high_count += 1
            elif sev == "info":
                med_count += 1
            else:
                low_count += 1
                
        metrics_record = ProjectMetrics(
            project_id=new_project.id,
            total_files=total_files,
            total_lines=total_lines,
            critical_issues=crit_count,
            high_issues=high_count,
            medium_issues=med_count,
            low_issues=low_count,
            quality_score=project_score
        )
        db.add(metrics_record)
        
        # Save ReviewReport
        report_summary = f"Code Review for {project_name}. Score: {project_score}/100. Total files: {total_files}. Total lines: {total_lines}."
        findings_json = [f.dict() for f in static_findings]
        review_report_record = ReviewReport(
            project_id=new_project.id,
            score=project_score,
            summary=report_summary,
            findings=findings_json
        )
        db.add(review_report_record)
        
        await db.commit()
 
        # Trigger background indexing for RAG search and Repo dependency mapping
        import asyncio
        from backend.services.rag_service import rag_service
        from backend.services.repo_understanding_service import repo_understanding_service
        
        asyncio.create_task(rag_service.build_index(extract_dir))
        asyncio.create_task(repo_understanding_service.build_repo_index(extract_dir))
 
        return ZipAnalysisResponse(
            success=True,
            total_files=total_files,
            total_lines=total_lines,
            languages=languages,
            folder_structure=tree,
            scores=scores_payload,
            findings=static_findings,
            workspace_path=extract_dir.replace("\\", "/")
        )
        
    except ValueError as val_err:
        logger.error(f"Archive safety validation failed: {val_err}")
        return ZipAnalysisResponse(
            success=False,
            total_files=0,
            total_lines=0,
            languages={},
            folder_structure=FolderNode(name="error", type="directory", path=""),
            error=str(val_err)
        )
    except Exception as e:
        logger.error(f"Internal error processing ZIP archive: {e}")
        return ZipAnalysisResponse(
            success=False,
            total_files=0,
            total_lines=0,
            languages={},
            folder_structure=FolderNode(name="error", type="directory", path=""),
            error="Failed to extract or analyze the uploaded ZIP file."
        )
    finally:
        # Cleanup temporary files (only remove zip, keep extract_dir if successful)
        try:
            if os.path.exists(temp_zip_path):
                os.remove(temp_zip_path)
            if not success_flag and os.path.exists(extract_dir):
                shutil.rmtree(extract_dir)
        except Exception as cleanup_err:
            logger.warning(f"Error cleaning up temp upload path/dir: {cleanup_err}")

@router.get("/file-content")
async def get_workspace_file_content(path: str):
    """
    Safely reads and returns the text content of a file within the extracted workspace.
    Guarded with absolute path confinement validation.
    """
    PROJECT_WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    temp_dir_abs = os.path.abspath(os.path.join(PROJECT_WORKSPACE_ROOT, "temp"))
    uploads_dir_abs = os.path.abspath(os.path.join(PROJECT_WORKSPACE_ROOT, "uploads"))
    
    # Resolve target file absolute path
    target_abs_path = os.path.abspath(path)
    
    # Security check: confinement validation to block directory traversal attacks
    if not (target_abs_path.startswith(temp_dir_abs) or target_abs_path.startswith(uploads_dir_abs)):
        logger.warning(f"Confinement breach attempt detected inside file-content API. Path: {path}")
        raise HTTPException(
            status_code=403,
            detail="Forbidden: Access is restricted to files within the project workspace directories."
        )
        
    if not os.path.exists(target_abs_path) or not os.path.isfile(target_abs_path):
        raise HTTPException(
            status_code=404,
            detail="Requested file does not exist."
        )
        
    try:
        with open(target_abs_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        return {"success": True, "content": content}
    except Exception as e:
        logger.error(f"Failed to read file {path}: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to read file contents: {str(e)}"
        )

@router.post("/github", response_model=ZipAnalysisResponse)
async def import_github_repository(
    request: GithubImportRequest,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    # Handle direct script execution calls without FastAPI routing injection
    session_ctx = None
    if not isinstance(db, AsyncSession):
        from backend.utils.db import AsyncSessionLocal
        session_ctx = AsyncSessionLocal()
        db = session_ctx
        
    if not isinstance(current_user, User):
        current_user = None
        
    try:
        return await _import_github_repository_impl(request, current_user, db)
    finally:
        if session_ctx:
            await session_ctx.close()

async def _import_github_repository_impl(
    request: GithubImportRequest,
    current_user: Optional[User],
    db: AsyncSession
):
    """
    Downloads a public GitHub repository ZIP archive, extracts it safely,
    and runs code quality, metrics and static analysis.
    """
    logger.info(f"Received GitHub import request: {request.github_url}")
    
    # Parse Owner and Repo from URL
    pattern = r"https?://(?:www\.)?github\.com/([^/]+)/([^/]+?)(?:\.git|/tree/([^/]+)|/)?$"
    match = re.match(pattern, request.github_url.strip())
    if not match:
        raise HTTPException(status_code=400, detail="Invalid GitHub repository URL format.")
    
    owner = match.group(1)
    repo = match.group(2)
    branch = match.group(3) or request.branch or None
    
    headers = {"User-Agent": "fastapi-code-reviewer-app"}
    
    if branch:
        download_url = f"https://api.github.com/repos/{owner}/{repo}/zipball/{branch}"
    else:
        download_url = f"https://api.github.com/repos/{owner}/{repo}/zipball"
        
    session_id = uuid.uuid4().hex
    temp_zip_path = os.path.join("temp", f"{session_id}.zip")
    extract_dir = os.path.join("temp", f"extracted_{session_id}")
    os.makedirs("temp", exist_ok=True)
    
    total_bytes = 0
    success_flag = False
    
    try:
        async with httpx.AsyncClient(follow_redirects=True) as client:
            # Try calling github api zipball endpoint
            response = await client.get(download_url, headers=headers, timeout=60.0)
            if response.status_code != 200:
                # Try fallback to public head archive zip
                fb_branch = branch or "main"
                fallback_url = f"https://github.com/{owner}/{repo}/archive/refs/heads/{fb_branch}.zip"
                logger.info(f"GitHub API zipball failed ({response.status_code}). Attempting public zip archive fallback: {fallback_url}")
                fb_response = await client.get(fallback_url, headers=headers, timeout=60.0)
                
                if fb_response.status_code != 200 and not branch:
                    # Try fallback to master
                    fallback_url_master = f"https://github.com/{owner}/{repo}/archive/refs/heads/master.zip"
                    logger.info(f"Public main zip fallback failed ({fb_response.status_code}). Attempting master: {fallback_url_master}")
                    master_response = await client.get(fallback_url_master, headers=headers, timeout=60.0)
                    if master_response.status_code != 200:
                        raise HTTPException(
                            status_code=404,
                            detail=f"GitHub repository zip archive could not be downloaded. Status: {master_response.status_code}"
                        )
                    final_response_content = master_response.content
                else:
                    if fb_response.status_code != 200:
                        raise HTTPException(
                            status_code=404,
                            detail=f"GitHub repository zip archive could not be downloaded. Status: {fb_response.status_code}"
                        )
                    final_response_content = fb_response.content
            else:
                final_response_content = response.content
                
            # Enforce 100MB limit on the content length
            total_bytes = len(final_response_content)
            if total_bytes > MAX_ZIP_UPLOAD_SIZE:
                raise HTTPException(
                    status_code=413,
                    detail="Downloaded GitHub repository archive exceeds the maximum allowed limit of 100MB."
                )
                
            with open(temp_zip_path, "wb") as buffer:
                buffer.write(final_response_content)
                
    except HTTPException:
        if os.path.exists(temp_zip_path):
            os.remove(temp_zip_path)
        raise
    except Exception as e:
        logger.error(f"Error fetching ZIP from GitHub: {e}")
        if os.path.exists(temp_zip_path):
            os.remove(temp_zip_path)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to fetch repository from GitHub: {str(e)}"
        )
        
    try:
        # Safe extraction
        safe_zip_extract(temp_zip_path, extract_dir)
        
        # Scan project files
        tree, total_files, total_lines, languages = scan_project_directory(extract_dir)
        
        # Run repository quality analysis
        quality_res = analysis_service.analyze_repository(extract_dir)
        
        # Run static analysis
        static_res = static_analysis_service.analyze_path(extract_dir)
 
        # Aggregate scores
        maint_score = quality_res.maintainability_score if quality_res.success else 85
        perf_score = quality_res.scalability_score if quality_res.success else 85
        
        static_findings = static_res.findings if static_res.success else []
        sec_deductions = 0
        for f in static_findings:
            if f.category.lower() == "security":
                if f.severity.lower() == "error":
                    sec_deductions += 15
                elif f.severity.lower() == "warning":
                    sec_deductions += 8
                else:
                    sec_deductions += 2
        security_score = max(0, 100 - sec_deductions)
        
        project_score = int((maint_score + perf_score + security_score) / 3)
 
        scores_payload = ProjectScores(
            project=project_score,
            security=security_score,
            performance=perf_score,
            maintainability=maint_score
        )
 
        success_flag = True

        # Create and persist Project record
        project_name = repo or "github_project"
        new_project = Project(
            name=project_name,
            user_id=current_user.id if current_user else None,
            workspace_path=extract_dir.replace("\\", "/")
        )
        db.add(new_project)
        await db.flush()  # generates new_project.id
        
        # Save UploadedFiles
        project_files = get_project_files(extract_dir)
        for filepath in project_files:
            rel_path = os.path.relpath(filepath, extract_dir).replace("\\", "/")
            fsize = os.path.getsize(filepath)
            lang = detect_language(filepath)
            
            uploaded_file_record = UploadedFile(
                project_id=new_project.id,
                filename=os.path.basename(filepath),
                file_path=rel_path,
                file_size=fsize,
                language=lang if lang != "binary" else None
            )
            db.add(uploaded_file_record)
            
        # Count issues for metrics
        crit_count = 0
        high_count = 0
        med_count = 0
        low_count = 0
        for f in static_findings:
            sev = f.severity.lower()
            if sev == "error":
                crit_count += 1
            elif sev == "warning":
                high_count += 1
            elif sev == "info":
                med_count += 1
            else:
                low_count += 1
                
        metrics_record = ProjectMetrics(
            project_id=new_project.id,
            total_files=total_files,
            total_lines=total_lines,
            critical_issues=crit_count,
            high_issues=high_count,
            medium_issues=med_count,
            low_issues=low_count,
            quality_score=project_score
        )
        db.add(metrics_record)
        
        # Save ReviewReport
        report_summary = f"Code Review for GitHub import {owner}/{repo}. Score: {project_score}/100. Total files: {total_files}. Total lines: {total_lines}."
        findings_json = [f.dict() for f in static_findings]
        review_report_record = ReviewReport(
            project_id=new_project.id,
            score=project_score,
            summary=report_summary,
            findings=findings_json
        )
        db.add(review_report_record)
        
        await db.commit()
 
        # Trigger background indexing for RAG search and Repo dependency mapping
        import asyncio
        from backend.services.rag_service import rag_service
        from backend.services.repo_understanding_service import repo_understanding_service
        
        asyncio.create_task(rag_service.build_index(extract_dir))
        asyncio.create_task(repo_understanding_service.build_repo_index(extract_dir))
 
        return ZipAnalysisResponse(
            success=True,
            total_files=total_files,
            total_lines=total_lines,
            languages=languages,
            folder_structure=tree,
            scores=scores_payload,
            findings=static_findings,
            workspace_path=extract_dir.replace("\\", "/")
        )
        
    except ValueError as val_err:
        logger.error(f"Archive safety validation failed: {val_err}")
        return ZipAnalysisResponse(
            success=False,
            total_files=0,
            total_lines=0,
            languages={},
            folder_structure=FolderNode(name="error", type="directory", path=""),
            error=str(val_err)
        )
    except Exception as e:
        logger.error(f"Internal error processing ZIP archive: {e}")
        return ZipAnalysisResponse(
            success=False,
            total_files=0,
            total_lines=0,
            languages={},
            folder_structure=FolderNode(name="error", type="directory", path=""),
            error="Failed to extract or analyze the downloaded GitHub repository."
        )
    finally:
        # Cleanup temporary files (only remove zip, keep extract_dir if successful)
        try:
            if os.path.exists(temp_zip_path):
                os.remove(temp_zip_path)
            if not success_flag and os.path.exists(extract_dir):
                shutil.rmtree(extract_dir)
        except Exception as cleanup_err:
            logger.warning(f"Error cleaning up temp upload path/dir: {cleanup_err}")

