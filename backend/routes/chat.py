import os
from fastapi import APIRouter, HTTPException, Depends
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from backend.models.schemas import ChatRequest, ChatResponse
from backend.services.gemini_service import gemini_service
from backend.services.groq_service import groq_service
from backend.utils.logger import logger
from backend.utils.db import get_db
from backend.routes.auth import get_current_user_optional
from backend.models.database import User, Project, ChatSession, ChatMessage
from backend.services.key_service import key_service

router = APIRouter(prefix="/api/chat", tags=["Chat"])

@router.post("", response_model=ChatResponse)
async def chat_with_agent(
    request: ChatRequest,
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
        return await _chat_with_agent_impl(request, current_user, db)
    finally:
        if session_ctx:
            await session_ctx.close()

async def _chat_with_agent_impl(
    request: ChatRequest,
    current_user: Optional[User],
    db: AsyncSession
):
    """
    Submits user prompt message thread and active code review/rewrite context
    to Groq Llama 3.3 70B or Gemini 1.5 Flash, returning the conversational answer.
    Retrieves relevant codebase chunks via RAG before generating the response.
    """
    logger.info(f"Received chat request using provider: {request.model_provider}")
    
    # 1. Resolve path confinement validation if workspace path is supplied
    if request.workspace_path:
        PROJECT_WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
        temp_dir_abs = os.path.abspath(os.path.join(PROJECT_WORKSPACE_ROOT, "temp"))
        uploads_dir_abs = os.path.abspath(os.path.join(PROJECT_WORKSPACE_ROOT, "uploads"))
        target_abs_path = os.path.abspath(request.workspace_path)
        
        is_allowed = (
            target_abs_path.startswith(temp_dir_abs) or 
            target_abs_path.startswith(uploads_dir_abs) or
            (os.getenv("ENV_MODE", "development").lower() != "production" and target_abs_path.startswith(os.path.abspath(PROJECT_WORKSPACE_ROOT)))
        )
        if not is_allowed:
            logger.warning(f"Confinement breach attempt in chat: {request.workspace_path}")
            raise HTTPException(
                status_code=403,
                detail="Forbidden: Target path is restricted to files within the project workspace directories."
            )
            
    # 2. Extract user's latest query
    last_user_query = ""
    for msg in reversed(request.messages):
        if msg.role == "user":
            last_user_query = msg.content
            break

    # Resolve active Project record and retrieve database metrics/findings context
    project = None
    project_context = ""
    if request.workspace_path:
        try:
            norm_path = request.workspace_path.replace("\\", "/")
            from sqlalchemy import select
            from backend.models.database import Project, ProjectMetrics, ReviewReport
            
            proj_result = await db.execute(select(Project).where(Project.workspace_path == norm_path))
            project = proj_result.scalars().first()
            
            if project:
                # Retrieve metrics
                metrics_res = await db.execute(
                    select(ProjectMetrics)
                    .where(ProjectMetrics.project_id == project.id)
                    .order_by(ProjectMetrics.created_at.desc())
                )
                metrics = metrics_res.scalars().first()
                
                # Retrieve review report
                report_res = await db.execute(
                    select(ReviewReport)
                    .where(ReviewReport.project_id == project.id)
                    .order_by(ReviewReport.created_at.desc())
                )
                report = report_res.scalars().first()
                
                if metrics or report:
                    project_context += f"--- ACTIVE PROJECT METRICS AND FINDINGS ---\n"
                    project_context += f"Project Name: {project.name}\n"
                    if metrics:
                        project_context += (
                            f"Quality Score: {metrics.quality_score}/100\n"
                            f"Total Files: {metrics.total_files}\n"
                            f"Total Lines: {metrics.total_lines}\n"
                            f"Issues Count - Critical: {metrics.critical_issues}, High: {metrics.high_issues}, "
                            f"Medium: {metrics.medium_issues}, Low: {metrics.low_issues}\n"
                        )
                    if report:
                        project_context += f"Review Report Summary:\n{report.summary}\n"
                        if report.findings and isinstance(report.findings, list):
                            project_context += "Key Code Issues:\n"
                            # Add top 15 key findings to context to prevent token bloat
                            for idx, f in enumerate(report.findings[:15]):
                                project_context += (
                                    f"- [{f.get('severity', 'medium').upper()}] {f.get('file')}:{f.get('line')} - "
                                    f"{f.get('message')} (Category: {f.get('category')})\n"
                                    f"  Fix: {f.get('recommendation')}\n"
                                )
                    project_context += f"--- END ACTIVE PROJECT METRICS AND FINDINGS ---\n\n"
        except Exception as db_err:
            logger.error(f"Failed to retrieve project context for chatbot: {db_err}")

    # 3. Retrieve codebase chunks via RAG
    rag_context = None
    if last_user_query:
        from backend.services.rag_service import rag_service
        
        # Auto-index workspace folder if currently unindexed
        if request.workspace_path and not rag_service.chunks_store:
            target_path = os.path.abspath(request.workspace_path)
            if os.path.isdir(target_path):
                logger.info(f"Auto-indexing workspace path: {target_path} for chat context...")
                await rag_service.build_index(target_path)
                
        # Query repository understanding if asking architectural questions
        arch_context = ""
        arch_keywords = ["architecture", "dependencies", "relationship", "design", "structure", "module", "coupling"]
        if request.workspace_path and any(kw in last_user_query.lower() for kw in arch_keywords):
            from backend.services.repo_understanding_service import repo_understanding_service
            
            # Auto-build repo index if currently unindexed
            if not repo_understanding_service.file_nodes:
                target_path = os.path.abspath(request.workspace_path)
                if os.path.isdir(target_path):
                    logger.info("Auto-building repository graph for architectural query...")
                    await repo_understanding_service.build_repo_index(target_path)
                    
            if repo_understanding_service.file_nodes:
                try:
                    repo_res = await repo_understanding_service.query_repository(last_user_query, top_k=2)
                    if repo_res.success:
                        import json
                        arch_context = (
                            f"--- RETRIEVED ARCHITECTURE & DEPENDENCY INFO ---\n"
                            f"Architectural Explanation:\n{repo_res.answer}\n"
                            f"Matched Dependency Graph Subgraph:\n{json.dumps(repo_res.dependency_subgraph, indent=2)}\n"
                            f"--- END RETRIEVED ARCHITECTURE & DEPENDENCY INFO ---\n\n"
                        )
                        logger.info("Retrieved repository understanding subgraph context.")
                except Exception as ex:
                    logger.error(f"Failed to query repository architecture map: {ex}")
                
        if rag_service.chunks_store:
            try:
                retrieved_chunks = await rag_service.query(last_user_query, top_k=5)
                if retrieved_chunks:
                    context_blocks = []
                    for idx, chunk in enumerate(retrieved_chunks):
                        context_blocks.append(
                            f"--- Retrieved Workspace Context Chunk #{idx+1} | File: {chunk.file_path} (Lines {chunk.start_line}-{chunk.end_line}) ---\n"
                            f"{chunk.content}"
                        )
                    rag_context = "\n\n".join(context_blocks)
                    logger.info(f"Successfully retrieved {len(retrieved_chunks)} RAG chunks for chat context.")
            except Exception as ex:
                logger.error(f"Failed to query RAG index for chat: {ex}")

        # Combine RAG and Architecture context
        if arch_context:
            rag_context = arch_context + (rag_context or "")

    # 4. Retrieve user key if authenticated
    user_key = None
    if current_user and hasattr(current_user, "id"):
        user_key = await key_service.get_user_key(db, current_user.id, request.model_provider)
        
    # Combine user review report with database project context summary
    combined_report = request.review_report or ""
    if project_context:
        combined_report = project_context + "\n" + combined_report

    try:
        if request.model_provider.lower() == "gemini":
            response_message = await gemini_service.chat(
                messages=request.messages,
                code=request.code,
                review_report=combined_report if combined_report else None,
                rewritten_code=request.rewritten_code,
                rag_context=rag_context,
                api_key=user_key
            )
        elif request.model_provider.lower() == "groq":
            response_message = await groq_service.chat(
                messages=request.messages,
                code=request.code,
                review_report=combined_report if combined_report else None,
                rewritten_code=request.rewritten_code,
                rag_context=rag_context,
                api_key=user_key
            )
        else:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid model provider '{request.model_provider}'. Must be 'gemini' or 'groq'."
            )
            
        # 5. Persist Chat session and messages to database
        try:
            # Get or create ChatSession if user is logged in
            if current_user:
                session_query = select(ChatSession).where(ChatSession.user_id == current_user.id)
                if project:
                    session_query = session_query.where(ChatSession.project_id == project.id)
                session_result = await db.execute(session_query)
                chat_session = session_result.scalars().first()
                
                if not chat_session:
                    # Create new session
                    title = f"Chat about {project.name}" if project else "General Code Chat"
                    chat_session = ChatSession(
                        user_id=current_user.id,
                        project_id=project.id if project else None,
                        title=title
                    )
                    db.add(chat_session)
                    await db.flush()  # generates chat_session.id
                    
                # Save user message
                user_msg = ChatMessage(
                    session_id=chat_session.id,
                    role="user",
                    content=last_user_query
                )
                # Save assistant message
                assistant_msg = ChatMessage(
                    session_id=chat_session.id,
                    role="assistant",
                    content=response_message
                )
                db.add(user_msg)
                db.add(assistant_msg)
                await db.commit()
        except Exception as db_err:
            logger.error(f"Failed to persist chat message in database: {db_err}")

        return ChatResponse(
            success=True,
            message=response_message
        )
    except Exception as e:
        logger.error(f"Chat execution failed: {e}")
        return ChatResponse(
            success=False,
            message="Failed to generate a chat response.",
            error=str(e)
        )

