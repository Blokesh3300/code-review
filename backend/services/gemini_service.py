import os
import json
from typing import Optional, List, Tuple
import google.generativeai as genai
from backend.utils.logger import logger
from backend.models.schemas import CodeReviewResponse, CodeRewriteResponse, CodeIssue, VideoReviewResponse, VisualIssue, ChatMessage

class GeminiService:
    def __init__(self):
        """
        Initializes the Gemini service using the environment API key.
        """
        self.api_key = os.getenv("GEMINI_API_KEY")
        self.configured = False
        
        if not self.api_key:
            logger.warning("GEMINI_API_KEY is not set in environment variables. Gemini service will run in mockup fallback mode.")
        else:
            try:
                genai.configure(api_key=self.api_key)
                self.configured = True
                logger.info("Gemini SDK configured successfully.")
            except Exception as e:
                logger.error(f"Failed to configure Gemini SDK: {e}")

    async def review_code(
        self, 
        code: str, 
        language: Optional[str] = None, 
        rules: Optional[List[str]] = None,
        api_key: Optional[str] = None
    ) -> CodeReviewResponse:
        """
        Sends code to Gemini (gemini-1.5-flash) for structural review.
        Audits code for bugs, security, performance, best practices, and maintainability.
        Returns a structured JSON response matching the CodeReviewResponse schema.
        """
        logger.info(f"GeminiService: Review requested for {language or 'unknown'} code")
        
        if not self.configured and not api_key:
            logger.warning("Gemini SDK not configured. Falling back to mockup review response.")
            return self._get_mockup_review(code, language)

        system_prompt = (
            "You are a production-ready AI Code Review Engine. Analyze the provided code snippet.\n"
            "You must audit the code for five distinct categories:\n"
            "1. bugs (logical errors, syntax flaws, incorrect parameters)\n"
            "2. security (injection, leaks, hardcoded credentials, buffer overflows)\n"
            "3. performance (excessive loops, time complexity, memory allocation leaks)\n"
            "4. best_practices (standard guidelines, modern abstractions)\n"
            "5. maintainability (nesting, formatting, duplication, code complexity)\n\n"
            "For each issue identified, you must return:\n"
            "- line: integer (line number of issue, or null)\n"
            "- severity: must be one of: 'critical', 'high', 'medium', 'low'\n"
            "- category: must be one of: 'bugs', 'security', 'performance', 'best_practices', 'maintainability'\n"
            "- message: detailed explanation of the issue\n"
            "- impact: detailed impact statement on what this issue causes at runtime or compilation\n"
            "- suggestion: recommended fix or refactoring advice\n\n"
            "You must also return:\n"
            "- score: integer between 0 and 100 representing overall code quality health\n"
            "- summary: high-level markdown summary of findings\n\n"
            "Your response MUST be a single, valid JSON object matching the following structure:\n"
            "{\n"
            "  \"score\": 80,\n"
            "  \"summary\": \"Summary message here\",\n"
            "  \"issues\": [\n"
            "    {\n"
            "      \"line\": 12,\n"
            "      \"severity\": \"high\",\n"
            "      \"category\": \"security\",\n"
            "      \"message\": \"Explanation\",\n"
            "      \"impact\": \"Impact of this bug\",\n"
            "      \"suggestion\": \"Fix code\"\n"
            "    }\n"
            "  ]\n"
            "}\n"
            "Do not add any text wrappers or formatting outside the JSON block."
        )

        user_content = f"Language: {language or 'Unknown'}\n"
        if rules:
            user_content += f"Custom Guidelines to Check:\n" + "\n".join(f"- {r}" for r in rules) + "\n"
        user_content += f"Source Code:\n```\n{code}\n```"

        try:
            # Configure structured JSON output format
            model = genai.GenerativeModel(
                model_name="gemini-1.5-flash",
                system_instruction=system_prompt,
                generation_config={"response_mime_type": "application/json", "temperature": 0.2},
                api_key=api_key
            )
            
            response = await model.generate_content_async(user_content)
            raw_json = response.text.strip()
            logger.debug(f"Received raw Gemini JSON response: {raw_json}")
            
            data = json.loads(raw_json)
            
            issues_list = []
            for issue_data in data.get("issues", []):
                issues_list.append(CodeIssue(
                    line=issue_data.get("line"),
                    severity=issue_data.get("severity", "medium").lower(),
                    category=issue_data.get("category", "best_practices").lower(),
                    message=issue_data.get("message", ""),
                    impact=issue_data.get("impact", ""),
                    suggestion=issue_data.get("suggestion")
                ))

            return CodeReviewResponse(
                success=True,
                score=data.get("score", 75),
                summary=data.get("summary", "AI review completed."),
                issues=issues_list
            )

        except Exception as e:
            logger.error(f"Error during Gemini code review: {e}", exc_info=True)
            return CodeReviewResponse(
                success=False,
                summary="An unexpected error occurred during the Gemini AI review.",
                issues=[],
                error=str(e)
            )

    def _get_mockup_review(self, code: str, language: Optional[str]) -> CodeReviewResponse:
        mock_issues = [
            CodeIssue(
                line=5,
                severity="medium",
                category="best_practices",
                message="Variable names should be more descriptive in production code.",
                impact="Reduces readability and increases cognitive load during maintenance cycles.",
                suggestion="Rename 'x' to 'user_count' for readability."
            ),
            CodeIssue(
                line=12,
                severity="high",
                category="security",
                message="Hardcoded secrets detected inside connection parameters.",
                impact="Exposes application credentials to any source file read actions.",
                suggestion="Use environment variables: database_pass = os.getenv('DB_PASSWORD')"
            )
        ]
        return CodeReviewResponse(
            success=True,
            score=82,
            summary="Gemini Mockup: Code contains naming violations and high severity credential exposures.",
            issues=mock_issues
        )

    async def rewrite_code(
        self, 
        code: str, 
        instructions: str, 
        language: Optional[str] = None,
        api_key: Optional[str] = None,
        is_second_pass: bool = False
    ) -> CodeRewriteResponse:
        """
        Sends code to Gemini (gemini-1.5-flash) for refactoring/rewriting.
        Refactors code to fix styling/bugs, optimize execution speed, patch security vulnerabilities,
        while strictly preserving the logical features.
        Returns a structured JSON response.
        """
        logger.info(f"GeminiService: Rewrite requested for {language or 'unknown'} code (second pass: {is_second_pass})")
        
        if not self.configured and not api_key:
            logger.warning("Gemini SDK not configured. Falling back to mockup rewrite response.")
            return self._get_mockup_rewrite(code, instructions)

        if is_second_pass:
            system_prompt = (
                "You are an expert AI Code Rewrite Engine. This is a SECOND PASS refactoring attempt.\n"
                "The previous attempt made no significant changes. You must perform an aggressive audit of the code to find hidden bugs, security vulnerabilities, or performance bottlenecks, and refactor the code to fix them.\n"
                "Focus heavily on:\n"
                "- Bug fixing: logical errors, edge cases, incorrect exception handling.\n"
                "- Optimization: reducing complexity, memory/allocation leaks, resource cleanup.\n"
                "- Security: input validation, preventing injection/overflows, hardcoded credentials.\n\n"
                "Your response must be a single, valid JSON object containing exactly the following keys:\n"
                "1. 'rewritten_code': a string containing the complete refactored source code.\n"
                "2. 'changes_made': a list of strings detailing general improvements and refactoring edits made.\n"
                "3. 'bugs_fixed': a list of strings detailing specific bugs that were identified and fixed.\n"
                "4. 'optimizations': a list of strings detailing specific performance or logic optimizations applied.\n"
                "5. 'explanation': a string detailing all the specific improvements made, including performance enhancements and architectural changes.\n\n"
                "If absolutely no improvements can be made, you must set 'rewritten_code' to 'No significant improvements found' and 'explanation' to 'No significant improvements found'.\n"
                "Do not add any additional explanations, formatting wrappers, or text outside the JSON block."
            )
        else:
            system_prompt = (
                "You are an expert AI Code Rewrite Engine. Refactor the provided code snippet based on the user's instructions.\n"
                "You must analyze the code and apply improvements across these categories:\n"
                "1. Bug detection and automatic bug fixing.\n"
                "2. Security hardening (fixing vulnerabilities, insecure API usage, input validation).\n"
                "3. Performance optimization (reducing time/space complexity, avoiding unnecessary allocations).\n"
                "4. Readability and maintainability improvements (removing dead code, simplifying nesting, naming variables clearly).\n"
                "5. Adding missing error handling and input validation.\n"
                "6. Adding clear, useful comments explaining complex logic.\n\n"
                "Your response must be a single, valid JSON object containing exactly the following keys:\n"
                "1. 'rewritten_code': a string containing the complete refactored source code.\n"
                "2. 'changes_made': a list of strings detailing general improvements and refactoring edits made.\n"
                "3. 'bugs_fixed': a list of strings detailing specific bugs that were identified and fixed.\n"
                "4. 'optimizations': a list of strings detailing specific performance or logic optimizations applied.\n"
                "5. 'explanation': a string detailing all the specific improvements made, including performance enhancements and architectural changes.\n\n"
                "If no improvements are possible or needed, you must set 'rewritten_code' to 'No significant improvements found' and 'explanation' to 'No significant improvements found'.\n"
                "Do not add any additional explanations, formatting wrappers, or text outside the JSON block."
            )

        user_content = f"Language: {language or 'Unknown'}\nInstructions: {instructions}\nSource Code:\n```\n{code}\n```"

        try:
            model = genai.GenerativeModel(
                model_name="gemini-1.5-flash",
                system_instruction=system_prompt,
                generation_config={"response_mime_type": "application/json", "temperature": 0.2},
                api_key=api_key
            )

            response = await model.generate_content_async(user_content)
            raw_json = response.text.strip()
            data = json.loads(raw_json)

            return CodeRewriteResponse(
                success=True,
                original_code=code,
                rewritten_code=data.get("rewritten_code", code),
                changes_made=data.get("changes_made", []),
                bugs_fixed=data.get("bugs_fixed", []),
                optimizations=data.get("optimizations", []),
                explanation=data.get("explanation", "Refactored code snippet.")
            )

        except Exception as e:
            logger.error(f"Error during Gemini code rewrite: {e}", exc_info=True)
            return CodeRewriteResponse(
                success=False,
                original_code=code,
                error=str(e)
            )

    def _get_mockup_rewrite(self, code: str, instructions: str) -> CodeRewriteResponse:
        mock_rewritten = f"{code}\n\n# Refactored according to instructions: {instructions}\n# (Gemini Boilerplate Mock Output)"
        return CodeRewriteResponse(
            success=True,
            original_code=code,
            rewritten_code=mock_rewritten,
            changes_made=["Applied coding guidelines and formatting"],
            bugs_fixed=["None identified in mockup"],
            optimizations=["None identified in mockup"],
            explanation="Gemini Mockup: Applied code improvements to address readability, performance, and security while maintaining code logic."
        )
            
    async def chat(
        self, 
        messages: List[ChatMessage], 
        code: Optional[str] = None, 
        review_report: Optional[str] = None, 
        rewritten_code: Optional[str] = None,
        rag_context: Optional[str] = None,
        api_key: Optional[str] = None
    ) -> str:
        """
        Runs an interactive chat conversation using gemini-1.5-flash.
        Injects active code context and review reports inside system prompts to allow answering codebase questions.
        """
        logger.info(f"GeminiService: Chat request with {len(messages)} messages.")
        
        if not self.configured and not api_key:
            logger.warning("Gemini SDK not configured. Returning mockup chatbot response.")
            return "Gemini Chat Mockup: I can see your active code context, but since the Gemini API key is missing, I am responding in demo mode. Please set `GEMINI_API_KEY` to enable live completions."

        system_instruction = (
            "You are an AI Code Companion. You help the developer audit, understand, and rewrite their code.\n"
            "You must answer coding questions, explain code review findings, suggest fixes, and write code examples.\n\n"
        )
        if code:
            system_instruction += f"--- START ACTIVE SOURCE CODE ---\n{code}\n--- END ACTIVE SOURCE CODE ---\n\n"
        if review_report:
            system_instruction += f"--- START CODE REVIEW DIAGNOSTICS REPORT ---\n{review_report}\n--- END CODE REVIEW DIAGNOSTICS REPORT ---\n\n"
        if rewritten_code:
            system_instruction += f"--- START REFACTORED/REWRITTEN CODE OUTPUT ---\n{rewritten_code}\n--- END REFACTORED/REWRITTEN CODE OUTPUT ---\n\n"
        if rag_context:
            system_instruction += f"--- START RETRIEVED WORKSPACE CODE CHUNKS ---\n{rag_context}\n--- END RETRIEVED WORKSPACE CODE CHUNKS ---\n\n"
            
        system_instruction += "Answer the user's prompt clearly, formatting code blocks using standard markdown."

        try:
            model = genai.GenerativeModel(
                model_name="gemini-1.5-flash",
                system_instruction=system_instruction,
                generation_config={"temperature": 0.5},
                api_key=api_key
            )

            gemini_contents = []
            for msg in messages:
                # Map roles: user -> user, assistant -> model
                role = "user" if msg.role == "user" else "model"
                gemini_contents.append({
                    "role": role,
                    "parts": [msg.content]
                })

            response = await model.generate_content_async(gemini_contents)
            return response.text.strip()
            
        except Exception as e:
            logger.error(f"Error during Gemini chat execution: {e}", exc_info=True)
            raise e

    async def review_video_frames(
        self,
        frames: List[Tuple[str, float]],
        api_key: Optional[str] = None
    ) -> VideoReviewResponse:
        """
        Sends extracted video frames to Gemini (gemini-1.5-flash) for visual analysis.
        Audits frames for UI flaws, UX bottlenecks, performance spinners, accessibility issues,
        and onscreen code errors.
        """
        logger.info(f"GeminiService: Visual video review requested with {len(frames)} frames")
        
        if not self.configured and not api_key:
            logger.warning("Gemini SDK not configured. Falling back to mockup video review.")
            return self._get_mockup_video_review()
            
        if not frames:
            logger.warning("No frames provided for review. Returning empty report.")
            return VideoReviewResponse(success=True)

        system_prompt = (
            "You are a QA automation and design audit specialist. Analyze the series of screenshots/frames from a screen recording of an application.\n"
            "Perform the following checks on the frames:\n"
            "1. OCR Text extraction: read any visible logs, error labels, stack traces, console outputs, or alerts.\n"
            "2. UI Problems: layout alignment issues, overlapping text, broken images, unstyled buttons, clipping issues.\n"
            "3. UX Problems: slow/confusing flows, visible waiting screens (loaders/spinners that appear over multiple seconds), missing form labels, redundant confirmations.\n"
            "4. Performance Issues: loading spinners, skeleton screen states (identify the timestamps where they occur and how long they last), lag indicators, frame drops.\n"
            "5. Accessibility Issues: color contrast issues, tiny font sizes, form elements without labels, poor contrast headers.\n\n"
            "Your response MUST be a single, valid JSON object with the following structure:\n"
            "{\n"
            "  \"ui_problems\": [\n"
            "    {\n"
            "      \"timestamp\": 2.0,\n"
            "      \"category\": \"ui_problem\",\n"
            "      \"message\": \"Detailed message here\",\n"
            "      \"severity\": \"high\",\n"
            "      \"recommendation\": \"Recommendation here\"\n"
            "    }\n"
            "  ],\n"
            "  \"ux_problems\": [],\n"
            "  \"performance_issues\": [],\n"
            "  \"accessibility_issues\": []\n"
            "}\n\n"
            "Rules for JSON response:\n"
            "- 'timestamp' must be a float indicating the second where the issue is visible.\n"
            "- 'category' must be one of: 'ui_problem', 'ux_problem', 'performance_issue', 'accessibility_issue'\n"
            "- 'severity' must be one of: 'critical', 'high', 'medium', 'low'\n"
            "- Do not wrap response in markdown code blocks. Return ONLY the raw JSON string.\n"
        )
        
        contents = [
            "Below are sequential frames from the screen recording. Inspect each frame carefully, run OCR, and identify all design, UX, and functional issues."
        ]
        
        from PIL import Image
        for filepath, timestamp in frames:
            contents.append(f"--- Frame at {timestamp:.2f} seconds ---")
            try:
                img = Image.open(filepath)
                contents.append(img)
            except Exception as e:
                logger.error(f"Failed to open frame image {filepath}: {e}")
                
        try:
            model = genai.GenerativeModel(
                model_name="gemini-1.5-flash",
                system_instruction=system_prompt,
                generation_config={"response_mime_type": "application/json", "temperature": 0.2},
                api_key=api_key
            )
            
            response = await model.generate_content_async(contents)
            raw_json = response.text.strip()
            logger.debug(f"Received raw Gemini Video Review JSON response: {raw_json}")
            
            data = json.loads(raw_json)
            
            # Map helper function to parse lists of issues
            def parse_issues(issue_list_data: List[dict], category: str) -> List[VisualIssue]:
                parsed = []
                for item in issue_list_data:
                    parsed.append(VisualIssue(
                        timestamp=float(item.get("timestamp", 0.0)),
                        category=category,
                        message=item.get("message", "No description provided"),
                        severity=item.get("severity", "medium").lower(),
                        recommendation=item.get("recommendation", "")
                    ))
                return parsed

            return VideoReviewResponse(
                success=True,
                ui_problems=parse_issues(data.get("ui_problems", []), "ui_problem"),
                ux_problems=parse_issues(data.get("ux_problems", []), "ux_problem"),
                performance_issues=parse_issues(data.get("performance_issues", []), "performance_issue"),
                accessibility_issues=parse_issues(data.get("accessibility_issues", []), "accessibility_issue")
            )
            
        except Exception as e:
            logger.error(f"Error during Gemini video review: {e}", exc_info=True)
            return VideoReviewResponse(
                success=False,
                error=f"Gemini API analysis failed: {str(e)}"
            )

    def _get_mockup_video_review(self) -> VideoReviewResponse:
        return VideoReviewResponse(
            success=True,
            ui_problems=[
                VisualIssue(
                    timestamp=1.5,
                    category="ui_problem",
                    message="Dashboard statistics cards are misaligned; the 'Security Score' card overlaps with the 'Performance Score' card.",
                    severity="medium",
                    recommendation="Apply a responsive grid layout (e.g. CSS Grid or Flexbox with wrap) and add media queries to handle smaller screen widths."
                ),
                VisualIssue(
                    timestamp=4.0,
                    category="ui_problem",
                    message="Submit button text is clipped vertically, showing only half of the letters.",
                    severity="low",
                    recommendation="Increase the button line-height or add appropriate vertical padding to ensure text content fits container constraints."
                )
            ],
            ux_problems=[
                VisualIssue(
                    timestamp=3.0,
                    category="ux_problem",
                    message="Missing form validation error message when submitting an empty email input; the page simply refreshes without feedback.",
                    severity="high",
                    recommendation="Add inline error messages next to the input field and prevent form submission using client-side validation."
                )
            ],
            performance_issues=[
                VisualIssue(
                    timestamp=2.0,
                    category="performance_issue",
                    message="A full-screen loading spinner blocks all user interaction for 2.5 seconds during the initial dashboard render.",
                    severity="medium",
                    recommendation="Optimize the initial API payload size and implement skeleton screen states to improve perceived performance."
                )
            ],
            accessibility_issues=[
                VisualIssue(
                    timestamp=0.5,
                    category="accessibility_issue",
                    message="Low contrast text detected on the footer links: grey text (#999999) on a white background (#FFFFFF).",
                    severity="medium",
                    recommendation="Change footer text color to a darker hue (e.g. #555555) to satisfy the WCAG AA contrast ratio requirement of 4.5:1."
                )
            ]
        )

# Global instance
gemini_service = GeminiService()

