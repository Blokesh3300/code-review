import os
import json
from typing import Optional, List
from groq import AsyncGroq
from backend.utils.logger import logger
from backend.models.schemas import CodeReviewResponse, CodeRewriteResponse, CodeIssue, ChatMessage

class GroqService:
    def __init__(self):
        """
        Initializes the Groq service using the environment API key.
        """
        self.api_key = os.getenv("GROQ_API_KEY")
        self.client = None
        
        if not self.api_key:
            logger.warning("GROQ_API_KEY is not set in environment variables. Groq service will run in mockup fallback mode.")
        else:
            try:
                self.client = AsyncGroq(api_key=self.api_key)
                logger.info("Groq service initialized with AsyncGroq client.")
            except Exception as e:
                logger.error(f"Failed to initialize AsyncGroq client: {e}")

    async def review_code(
        self, 
        code: str, 
        language: Optional[str] = None, 
        rules: Optional[List[str]] = None,
        api_key: Optional[str] = None
    ) -> CodeReviewResponse:
        """
        Sends code to Groq Llama 3.3 70B for structural review.
        Audits code for bugs, security, performance, best practices, and maintainability.
        Returns a structured JSON response matching the CodeReviewResponse schema.
        """
        logger.info(f"GroqService: Llama 3.3 70B review requested for {language or 'unknown'} code")
        
        client = AsyncGroq(api_key=api_key) if api_key else self.client
        if not client:
            logger.warning("Groq client not initialized. Falling back to mockup review response.")
            return self._get_mockup_review(code, language)

        # Build prompt instructing the model to review and reply strictly in structured JSON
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
            "Do not add any markup, text wrapper, markdown wrappers (like ```json), or annotations outside the JSON block."
        )

        user_content = f"Language: {language or 'Unknown'}\n"
        if rules:
            user_content += f"Custom Guidelines to Check:\n" + "\n".join(f"- {r}" for r in rules) + "\n"
        user_content += f"Source Code:\n```\n{code}\n```"

        try:
            chat_completion = await client.chat.completions.create(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_content}
                ],
                model="llama-3.3-70b-versatile",
                response_format={"type": "json_object"},
                temperature=0.2
            )

            raw_json = chat_completion.choices[0].message.content
            logger.debug(f"Received raw Groq JSON response: {raw_json}")
            
            data = json.loads(raw_json)
            
            # Map raw JSON to Pydantic schemas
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
                score=data.get("score", 70),
                summary=data.get("summary", "AI review completed."),
                issues=issues_list
            )

        except Exception as e:
            logger.error(f"Error during Groq Llama 3.3 70B code review: {e}", exc_info=True)
            return CodeReviewResponse(
                success=False,
                summary="An unexpected error occurred during the Groq AI review.",
                issues=[],
                error=str(e)
            )

    def _get_mockup_review(self, code: str, language: Optional[str]) -> CodeReviewResponse:
        """
        Fallback mock reviewer for testing when API key is missing.
        """
        mock_issues = [
            CodeIssue(
                line=3,
                severity="critical",
                category="security",
                message="Hardcoded secrets detected inside connection parameters.",
                impact="Exposes application credentials to any source file read actions.",
                suggestion="Use environment variables: database_pass = os.getenv('DB_PASSWORD')"
            ),
            CodeIssue(
                line=10,
                severity="high",
                category="performance",
                message="Excessive query lookups inside loop iterations (N+1 query problem).",
                impact="Leads to memory bloat and database thread starvation under high volume.",
                suggestion="Refactor using join operations or batch queries outside loop blocks."
            )
        ]
        return CodeReviewResponse(
            success=True,
            score=65,
            summary="Groq Llama 3.3 70B Mockup: Code contains critical credential leakage and performance bottlenecks.",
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
        Sends code to Groq Llama 3.3 70B for refactoring/rewriting.
        """
        logger.info(f"GroqService: Rewrite requested for {language or 'unknown'} code (second pass: {is_second_pass})")
        
        client = AsyncGroq(api_key=api_key) if api_key else self.client
        if not client:
            logger.warning("Groq client not initialized. Falling back to mockup rewrite response.")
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
                "Do not add any additional explanations, formatting wrappers (like ```json), or markup outside the JSON block."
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
                "Do not add any additional explanations, formatting wrappers (like ```json), or markup outside the JSON block."
            )

        user_content = f"Language: {language or 'Unknown'}\nInstructions: {instructions}\nSource Code:\n```\n{code}\n```"

        try:
            chat_completion = await client.chat.completions.create(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_content}
                ],
                model="llama-3.3-70b-versatile",
                response_format={"type": "json_object"},
                temperature=0.2
            )

            raw_json = chat_completion.choices[0].message.content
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
            logger.error(f"Error during Groq Llama 3.3 70B code rewrite: {e}", exc_info=True)
            return CodeRewriteResponse(
                success=False,
                original_code=code,
                error=str(e)
            )

    def _get_mockup_rewrite(self, code: str, instructions: str) -> CodeRewriteResponse:
        mock_rewritten = f"{code}\n\n# Refactored according to instructions: {instructions}\n# (Groq Llama 3.3 70B Boilerplate Mock Output)"
        return CodeRewriteResponse(
            success=True,
            original_code=code,
            rewritten_code=mock_rewritten,
            changes_made=["Applied coding guidelines and formatting"],
            bugs_fixed=["None identified in mockup"],
            optimizations=["None identified in mockup"],
            explanation="Groq Llama 3.3 70B Mockup: Applied code improvements to address readability, performance, and security while maintaining code logic."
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
        Runs an interactive chat conversation using Groq Llama 3.3 70B.
        Injects active code context and review reports inside system prompts to allow answering codebase questions.
        """
        logger.info(f"GroqService: Chat request with {len(messages)} messages.")
        
        client = AsyncGroq(api_key=api_key) if api_key else self.client
        if not client:
            logger.warning("Groq client not initialized. Returning mockup chatbot response.")
            return "Groq Chat Mockup: I can see your active code context, but since the Groq API key is missing, I am responding in demo mode. Please set `GROQ_API_KEY` to enable live completions."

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
            groq_messages = [{"role": "system", "content": system_instruction}]
            for msg in messages:
                groq_messages.append({
                    "role": msg.role,
                    "content": msg.content
                })

            chat_completion = await client.chat.completions.create(
                messages=groq_messages,
                model="llama-3.3-70b-versatile",
                temperature=0.5
            )

            return chat_completion.choices[0].message.content.strip()
            
        except Exception as e:
            logger.error(f"Error during Groq Llama 3.3 70B chat execution: {e}", exc_info=True)
            raise e

# Global instance
groq_service = GroqService()
