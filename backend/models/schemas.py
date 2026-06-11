from __future__ import annotations
import re
from pydantic import BaseModel, Field, field_validator
from typing import List, Optional, Dict

class CodeIssue(BaseModel):
    line: Optional[int] = Field(None, description="The line number where the issue occurs, if applicable")
    severity: str = Field(..., description="Severity of the issue (e.g., critical, high, medium, low)")
    category: str = Field(..., description="Category of the issue (e.g., bugs, security, performance, best_practices, maintainability)")
    message: str = Field(..., description="A description of the identified issue")
    impact: Optional[str] = Field(None, description="The runtime or codebase impact of this issue")
    suggestion: Optional[str] = Field(None, description="Recommended replacement code or remediation action")
    agent: Optional[str] = Field(None, description="The expert agent that identified this issue (multi-agent mode)")

class CodeReviewRequest(BaseModel):
    code: str = Field(..., description="Raw source code content to review")
    language: Optional[str] = Field(None, description="Programming language (e.g., python, javascript)")
    rules: Optional[List[str]] = Field(None, description="Custom guidelines or rules to check against")
    model_provider: str = Field("gemini", description="AI provider to use ('gemini' or 'groq')")
    review_mode: str = Field("single", description="Review mode ('single' or 'multi_agent')")

class CodeReviewResponse(BaseModel):
    success: bool = Field(..., description="Indicates if the review was successful")
    score: Optional[int] = Field(None, description="Overall code quality score out of 100")
    summary: str = Field(..., description="High-level summary of the code review findings")
    issues: List[CodeIssue] = Field(default=[], description="List of specific code issues identified")
    error: Optional[str] = Field(None, description="Error details, if success is False")

class CodeRewriteRequest(BaseModel):
    code: str = Field(..., description="Raw source code content to rewrite/refactor")
    language: Optional[str] = Field(None, description="Programming language")
    instructions: str = Field(..., description="Instructions on how to refactor or rewrite the code")
    model_provider: str = Field("gemini", description="AI provider to use ('gemini' or 'groq')")

class CodeRewriteResponse(BaseModel):
    success: bool = Field(..., description="Indicates if the rewrite was successful")
    original_code: str = Field(..., description="The original source code provided")
    rewritten_code: Optional[str] = Field(None, description="The refactored/rewritten code")
    changes_made: Optional[List[str]] = Field(default=[], description="List of specific changes made")
    bugs_fixed: Optional[List[str]] = Field(default=[], description="List of specific bugs fixed")
    optimizations: Optional[List[str]] = Field(default=[], description="List of specific optimizations applied")
    explanation: Optional[str] = Field(None, description="A detailed explanation of the changes made")
    error: Optional[str] = Field(None, description="Error details, if success is False")

class FolderNode(BaseModel):
    name: str = Field(..., description="Name of the file or folder")
    type: str = Field(..., description="'file' or 'directory'")
    path: str = Field(..., description="Relative path within the zip archive")
    language: Optional[str] = Field(None, description="Language of the file if detected")
    lines: Optional[int] = Field(None, description="Number of lines in the file")
    children: Optional[List[FolderNode]] = Field(None, description="Children nodes if it is a directory")

class ProjectScores(BaseModel):
    project: int = Field(..., description="Overall Project Quality Score (0-100)")
    security: int = Field(..., description="Security Health Score (0-100)")
    performance: int = Field(..., description="Performance Health Score (0-100)")
    maintainability: int = Field(..., description="Maintainability Health Score (0-100)")

class ZipAnalysisResponse(BaseModel):
    success: bool = Field(..., description="Indicates if the analysis was successful")
    total_files: int = Field(..., description="Total number of valid files scanned")
    total_lines: int = Field(..., description="Total lines of code scanned")
    languages: Dict[str, int] = Field(..., description="Breakdown of file count or line count per language")
    folder_structure: FolderNode = Field(..., description="Hierarchical tree node representing the folder structure")
    scores: Optional[ProjectScores] = Field(None, description="Aggregated quality scores for dashboard")
    findings: Optional[List[StaticFinding]] = Field(None, description="All static code review findings collected during scan")
    workspace_path: Optional[str] = Field(None, description="The relative path of the active extracted workspace")
    error: Optional[str] = Field(None, description="Error message if analysis failed")

# Rebuild model for recursive reference resolving in Pydantic v2
FolderNode.model_rebuild()

class ProjectAnalysisRequest(BaseModel):
    path: str = Field(..., description="Absolute directory path of the project to analyze")

class ProjectAnalysisResponse(BaseModel):
    success: bool = Field(..., description="Indicates if the analysis was successful")
    architecture_score: int = Field(..., description="Calculated Architecture score (0-100)")
    maintainability_score: int = Field(..., description="Calculated Maintainability score (0-100)")
    scalability_score: int = Field(..., description="Calculated Scalability score (0-100)")
    folder_structure_issues: List[str] = Field(default=[], description="Folder structure and nesting issues identified")
    architecture_issues: List[str] = Field(default=[], description="Architecture layout, coupling and modularity issues")
    naming_convention_issues: List[str] = Field(default=[], description="File, variable, and casing standard issues")
    duplicate_code_issues: List[str] = Field(default=[], description="Identical or highly matching code blocks identified")
    large_files_issues: List[str] = Field(default=[], description="Large file sizing or line count threshold violations")
    dead_code_issues: List[str] = Field(default=[], description="Unused import blocks, packages or unreferenced functions")
    dependency_issues: List[str] = Field(default=[], description="Circular imports or missing requirement packages")
    error: Optional[str] = Field(None, description="Error details, if success is False")

class StaticFinding(BaseModel):
    severity: str = Field(..., description="Severity level of the finding (e.g. info, warning, error, convention)")
    category: str = Field(..., description="Category (e.g. security, complexity, style, syntax)")
    file: str = Field(..., description="Relative file path where finding was found")
    line: int = Field(..., description="Line number of finding")
    message: str = Field(..., description="Description of the finding")
    recommendation: str = Field(..., description="Recommendation to solve the issue")

class StaticAnalysisResponse(BaseModel):
    success: bool = Field(..., description="Indicates if static analysis succeeded")
    findings: List[StaticFinding] = Field(default=[], description="Normalized static analysis findings")
    summary: str = Field(..., description="Summary overview of the analysis results")
    error: Optional[str] = Field(None, description="Error message details if failed")

class ChatMessage(BaseModel):
    role: str = Field(..., description="The role of the message sender (user, assistant, system)")
    content: str = Field(..., description="The text content of the message")

class ChatRequest(BaseModel):
    messages: List[ChatMessage] = Field(..., description="The conversational history of messages")
    code: Optional[str] = Field(None, description="Active uploaded code context")
    review_report: Optional[str] = Field(None, description="Active review diagnostics report context")
    rewritten_code: Optional[str] = Field(None, description="Active refactored code context")
    model_provider: str = Field("gemini", description="AI provider to handle chat (gemini or groq)")
    workspace_path: Optional[str] = Field(None, description="Active workspace root directory path")

class ChatResponse(BaseModel):
    success: bool = Field(..., description="Indicates if chat generated a response successfully")
    message: str = Field(..., description="The response message generated by the AI assistant")
    error: Optional[str] = Field(None, description="Error message if chat failed")

class VisualIssue(BaseModel):
    timestamp: float = Field(..., description="Timestamp in seconds from the start of the video")
    category: str = Field(..., description="Category of the issue: 'ui_problem', 'ux_problem', 'performance_issue', 'accessibility_issue'")
    message: str = Field(..., description="Description of the issue")
    severity: str = Field(..., description="Severity level of the issue: 'critical', 'high', 'medium', 'low'")
    recommendation: str = Field(..., description="Remediation recommendation")

class VideoReviewResponse(BaseModel):
    success: bool = Field(..., description="Indicates if the review was successful")
    ui_problems: List[VisualIssue] = Field(default=[], description="List of UI Problems")
    ux_problems: List[VisualIssue] = Field(default=[], description="List of UX Problems")
    performance_issues: List[VisualIssue] = Field(default=[], description="List of Performance Issues")
    accessibility_issues: List[VisualIssue] = Field(default=[], description="List of Accessibility Issues")
    error: Optional[str] = Field(None, description="Error message if review failed")

class RAGIndexRequest(BaseModel):
    path: str = Field(..., description="Absolute path to the repository directory to index")

class RAGIndexResponse(BaseModel):
    success: bool = Field(..., description="Indicates if indexing was successful")
    total_files: int = Field(..., description="Total files indexed")
    total_chunks: int = Field(..., description="Total chunks created")
    error: Optional[str] = Field(None, description="Error details if failed")

class RAGQueryRequest(BaseModel):
    query: str = Field(..., description="Query string or question about the codebase")
    top_k: int = Field(5, description="Number of relevant chunks to retrieve")

class RAGChunkInfo(BaseModel):
    file_path: str = Field(..., description="Relative file path of the source file")
    content: str = Field(..., description="The chunk code or text content")
    start_line: int = Field(..., description="Starting line number of this chunk")
    end_line: int = Field(..., description="Ending line number of this chunk")
    score: float = Field(..., description="Similarity distance score")

class RAGQueryResponse(BaseModel):
    success: bool = Field(..., description="Indicates if query was successful")
    answer: str = Field(..., description="LLM answered response generated using the retrieved context")
    retrieved_chunks: List[RAGChunkInfo] = Field(default=[], description="List of retrieved relevant code chunks")
    error: Optional[str] = Field(None, description="Error details if failed")

class SeverityCount(BaseModel):
    critical: int = Field(0, description="Count of critical issues")
    high: int = Field(0, description="Count of high issues")
    medium: int = Field(0, description="Count of medium issues")
    low: int = Field(0, description="Count of low issues")

class ProjectMetrics(BaseModel):
    project_score: int = Field(..., description="Project quality score (0-100)")
    security_score: int = Field(..., description="Security quality score (0-100)")
    performance_score: int = Field(..., description="Performance quality score (0-100)")
    maintainability_score: int = Field(..., description="Maintainability quality score (0-100)")
    total_files: int = Field(..., description="Total files scanned")
    total_lines: int = Field(..., description="Total lines of code scanned")

class ReportGenerateRequest(BaseModel):
    executive_summary: str = Field(..., description="High-level summary overview of the project state")
    findings: List[str] = Field(..., description="List of key findings identified in the project")
    severity_counts: SeverityCount = Field(..., description="Counts of issues per severity level")
    recommendations: List[str] = Field(..., description="Actionable recommendations for fixes")
    rewritten_code_samples: Dict[str, str] = Field(default={}, description="Dict mapping file paths to their rewritten/improved versions")
    project_metrics: ProjectMetrics = Field(..., description="Metadata metrics and health scores")
    export_format: str = Field("json", description="Target export format: 'pdf', 'markdown', 'html', 'json'")

class ReportGenerateResponse(BaseModel):
    success: bool = Field(..., description="Indicates if report generation was successful")
    format: str = Field(..., description="Export format generated")
    content: Optional[str] = Field(None, description="String content (for JSON, Markdown, HTML)")
    pdf_base64: Optional[str] = Field(None, description="Base64 encoded PDF binary string (for PDF format)")
    error: Optional[str] = Field(None, description="Error details if failed")

class UserRegisterRequest(BaseModel):
    email: str = Field(..., description="User email address")
    password: str = Field(..., description="User password (minimum 8 characters, with uppercase and numbers)")

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        email_clean = v.strip().lower()
        pattern = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
        if not re.match(pattern, email_clean):
            raise ValueError("Invalid email format")
        return email_clean

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters long")
        if not any(c.isupper() for c in v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one number")
        return v

class UserLoginRequest(BaseModel):
    email: str = Field(..., description="User email address")
    password: str = Field(..., description="User password")

class ForgotPasswordRequest(BaseModel):
    email: str = Field(..., description="User email address")

class ResetPasswordRequest(BaseModel):
    token: str = Field(..., description="Reset password token")
    new_password: str = Field(..., description="New password (minimum 8 characters, with uppercase and numbers)")

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters long")
        if not any(c.isupper() for c in v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one number")
        return v

class AuthResponse(BaseModel):
    success: bool = Field(..., description="Indicates if auth succeeded")
    token: Optional[str] = Field(None, description="JWT Access Token")
    message: Optional[str] = Field(None, description="Optional success message")
    error: Optional[str] = Field(None, description="Error details if failed")
    verification_url: Optional[str] = Field(None, description="Verification URL for testing / dev mode")
    verification_token: Optional[str] = Field(None, description="Verification token for testing / dev mode")
    auto_verified: Optional[bool] = Field(None, description="Indicates if account was automatically verified")


class UserProfileResponse(BaseModel):
    success: bool = Field(..., description="Indicates if request succeeded")
    id: str = Field(..., description="User ID")
    email: str = Field(..., description="User email")
    is_verified: bool = Field(..., description="Verification status")

class APIKeySaveRequest(BaseModel):
    provider: str = Field(..., description="The key provider: 'gemini' or 'groq'")
    api_key: str = Field(..., description="The raw API key to encrypt and store")

class APIKeyStatusResponse(BaseModel):
    success: bool = Field(..., description="Indicates if operation succeeded")
    has_key: bool = Field(..., description="Indicates if key is present for the provider")
    masked_key: Optional[str] = Field(None, description="Masked key prefix/suffix for display")
    error: Optional[str] = Field(None, description="Error details if failed")

class RepoIndexRequest(BaseModel):
    path: str = Field(..., description="Absolute path to the repository directory to index")

class RepoIndexResponse(BaseModel):
    success: bool = Field(..., description="Indicates if indexing was successful")
    total_files: int = Field(..., description="Total files mapped")
    dependency_graph: Dict[str, List[str]] = Field(default={}, description="Mapping of relative file paths to local imports")
    error: Optional[str] = Field(None, description="Error message if indexing failed")

class RepoQueryRequest(BaseModel):
    query: str = Field(..., description="Query string asking about codebase architecture or logic flow")
    top_k: int = Field(3, description="Number of direct files to retrieve")

class RepoQueryResponse(BaseModel):
    success: bool = Field(..., description="Indicates if query executed successfully")
    answer: str = Field(..., description="Synthesized explanation from LLM using the dependency context")
    retrieved_files: List[str] = Field(default=[], description="List of matched files")
    dependency_subgraph: Dict[str, List[str]] = Field(default={}, description="The local dependency connections between retrieved modules")
    error: Optional[str] = Field(None, description="Error details if query failed")

class GithubImportRequest(BaseModel):
    github_url: str = Field(..., description="The GitHub repository URL to import")
    branch: Optional[str] = Field(None, description="Optional branch/ref name, defaults to main/master")







