import os
import json
import asyncio
from typing import Optional, List, Dict
import google.generativeai as genai
from groq import AsyncGroq
from backend.utils.logger import logger
from backend.models.schemas import CodeReviewResponse, CodeIssue

# Define the specialized system instruction prompt for each reviewer agent
AGENT_PROMPTS = {
    "Security": (
        "You are an AI Security Code Reviewer. Audit the provided code specifically for security vulnerabilities.\n"
        "Inspect for: OWASP Top 10 vulnerabilities, injection flaws (SQL, command, XSS), hardcoded passwords or API keys,\n"
        "buffer overflows, weak cryptographic operations, access control issues, and path traversal.\n"
        "Focus ONLY on security problems. Do not flag generic performance or coding style issues unless they introduce a security hole.\n"
    ),
    "Performance": (
        "You are an AI Performance Code Reviewer. Audit the provided code specifically for performance and resource optimization problems.\n"
        "Inspect for: high algorithmic complexity (e.g. O(N^2) loops), memory leaks, excessive object instantiations, blockages, database\n"
        "query inefficiencies (e.g. N+1 queries), unclosed network/file connections, and concurrency issues.\n"
        "Focus ONLY on performance and resource efficiency. Do not flag styling or security issues unless they bottleneck execution speed.\n"
    ),
    "Bug Detector": (
        "You are an AI Bug and Error Detector. Audit the provided code specifically for bugs, logical flaws, and syntax errors.\n"
        "Inspect for: null pointer reference risks, index out of bounds, infinite loops, unhandled runtime exceptions, boundary errors,\n"
        "incorrect boolean conditions, type violations, and code correctness.\n"
        "Focus ONLY on correctness errors and bugs. Do not flag naming conventions or minor performance tweaks.\n"
    ),
    "Architecture": (
        "You are an AI Architecture and Design Pattern Reviewer. Audit the provided code specifically for design quality and modularity.\n"
        "Inspect for: violation of SOLID principles, tight coupling, weak cohesion, circular dependencies, modular design standard violations,\n"
        "inappropriate separation of concerns, and usage of antipatterns.\n"
        "Focus ONLY on architectural layout and design logic. Do not flag minor syntax bugs or code comments.\n"
    ),
    "Maintainability": (
        "You are an AI Maintainability and Code Quality Reviewer. Audit the provided code specifically for code readability and refactoring ease.\n"
        "Inspect for: code formatting, complex conditional nesting, long methods, name capitalization conventions, dead or unused import statements,\n"
        "code duplication, and lack of docstrings/comments.\n"
        "Focus ONLY on styling standards, complexity, and maintainability. Do not flag critical correctness bugs or performance loops.\n"
    )
}

# General output formatting requirements for every reviewer agent
OUTPUT_FORMAT_PROMPT = (
    "\nFor each issue identified, you must return exactly:\n"
    "- line: integer (line number of issue, or null if general)\n"
    "- severity: must be one of: 'critical', 'high', 'medium', 'low'\n"
    "- category: must be one of: 'bugs', 'security', 'performance', 'best_practices', 'maintainability'\n"
    "- message: detailed explanation of the issue\n"
    "- impact: detailed impact statement on what this issue causes at runtime or compilation\n"
    "- suggestion: recommended fix or refactored code advice\n\n"
    "You must also return:\n"
    "- score: integer between 0 and 100 representing overall health for your specific category\n"
    "- summary: concise markdown summary of findings in your domain\n\n"
    "Your response MUST be a single, valid JSON object matching the following structure:\n"
    "{\n"
    "  \"score\": 85,\n"
    "  \"summary\": \"Summary of findings\",\n"
    "  \"issues\": [\n"
    "    {\n"
    "      \"line\": 15,\n"
    "      \"severity\": \"medium\",\n"
    "      \"category\": \"security\",\n"
    "      \"message\": \"Explanation\",\n"
    "      \"impact\": \"Impact of this issue\",\n"
    "      \"suggestion\": \"Suggested fix\"\n"
    "    }\n"
    "  ]\n"
    "}\n"
    "Do not add any additional text wrappers, explanations, or markdown code blocks (e.g. ```json) outside the JSON block."
)

MOCK_FINDINGS = {
    "Security": {
        "score": 70,
        "summary": "Mock Security Audit: Identified potential plaintext credentials and missing input boundary checks.",
        "issues": [
            {
                "line": 8,
                "severity": "critical",
                "category": "security",
                "message": "Hardcoded database password or access token detected.",
                "impact": "Exposes infrastructure credentials if the codebase is exposed or shared.",
                "suggestion": "Read connection parameters from configuration or environment: `os.getenv('DATABASE_PASSWORD')`."
            }
        ]
    },
    "Performance": {
        "score": 75,
        "summary": "Mock Performance Audit: Identified potential memory leaks from unclosed file descriptors.",
        "issues": [
            {
                "line": 22,
                "severity": "high",
                "category": "performance",
                "message": "File open action without context manager or explicit close call.",
                "impact": "Can lead to file descriptor exhaustion in high-volume production loops.",
                "suggestion": "Refactor using `with open(filepath) as f:` context wrapper."
            }
        ]
    },
    "Bug Detector": {
        "score": 85,
        "summary": "Mock Bug Detector Audit: Basic logic flow is correct, but division by zero risk exists.",
        "issues": [
            {
                "line": 34,
                "severity": "medium",
                "category": "bugs",
                "message": "Potential division by zero if total_items parameter resolves to 0.",
                "impact": "Triggers runtime crash (ZeroDivisionError) terminating execution flow.",
                "suggestion": "Add validation guard: `if total_items == 0: return 0`"
            }
        ]
    },
    "Architecture": {
        "score": 80,
        "summary": "Mock Architecture Audit: Code structure is functional, but lacks layered modularity.",
        "issues": [
            {
                "line": None,
                "severity": "medium",
                "category": "best_practices",
                "message": "Coupling violation: Controller logic directly manipulates database raw transactions.",
                "impact": "Reduces modularity, making unit testing and database schema swaps complex.",
                "suggestion": "Extract transaction queries into a separate service or repository layer."
            }
        ]
    },
    "Maintainability": {
        "score": 68,
        "summary": "Mock Maintainability Audit: Identified naming style violations and high cognitive nesting.",
        "issues": [
            {
                "line": 14,
                "severity": "low",
                "category": "maintainability",
                "message": "Deeply nested conditional block (3+ levels deep).",
                "impact": "Increases cognitive load and probability of logic errors during code modifications.",
                "suggestion": "Refactor utilizing guard clauses to return early and flatten logic."
            }
        ]
    }
}


class MultiAgentReviewService:
    def __init__(self):
        self.gemini_key = os.getenv("GEMINI_API_KEY")
        self.groq_key = os.getenv("GROQ_API_KEY")

    async def review_code(
        self,
        code: str,
        language: Optional[str] = None,
        rules: Optional[List[str]] = None,
        model_provider: str = "gemini",
        api_key: Optional[str] = None
    ) -> CodeReviewResponse:
        """
        Runs 5 specialized reviewer agents in parallel using asyncio.gather.
        Merges summaries, aggregates score, and compiles unified report.
        """
        logger.info(f"MultiAgentReview: Initializing deep audit using {model_provider}")
        
        # 1. Check client availability
        has_key = api_key or (self.gemini_key if model_provider == "gemini" else self.groq_key)
        if not has_key:
            logger.warning("No API key available for multi-agent review. Returning mockup report.")
            return self._get_mockup_unified_report()

        # 2. Spawn concurrent review tasks for the 5 agents
        agent_names = list(AGENT_PROMPTS.keys())
        tasks = [
            self._run_agent_review(
                agent_name=name,
                code=code,
                language=language,
                rules=rules,
                model_provider=model_provider,
                api_key=api_key
            )
            for name in agent_names
        ]

        # 3. Wait for all agents to finish (concurrently)
        results = await asyncio.gather(*tasks)

        # 4. Merge results
        merged_issues = []
        score_sum = 0
        summary_blocks = []
        
        for name, res in zip(agent_names, results):
            score_sum += res.get("score", 80)
            summary_blocks.append(f"### {name} Reviewer Summary\n{res.get('summary', '')}")
            
            for issue_data in res.get("issues", []):
                # Decorate issue with agent attribute
                issue = CodeIssue(
                    line=issue_data.get("line"),
                    severity=issue_data.get("severity", "medium").lower(),
                    category=issue_data.get("category", "best_practices").lower(),
                    message=f"[{name} Agent] {issue_data.get('message', '')}",
                    impact=issue_data.get("impact", ""),
                    suggestion=issue_data.get("suggestion")
                )
                # We can store the agent name in agent decorator if supported, otherwise inside message is fine
                # Pydantic schema will support it after modification.
                # Let's set it dynamically if it exists on the schema
                if hasattr(issue, "agent"):
                    setattr(issue, "agent", name)
                merged_issues.append(issue)

        # 5. Calculate aggregated score based on severity weights
        # Deduct from 100 based on issues found to guarantee that severe bugs pull down score
        score_deductions = 0
        for issue in merged_issues:
            sev = issue.severity.lower()
            if sev == "critical":
                score_deductions += 15
            elif sev == "high":
                score_deductions += 8
            elif sev == "medium":
                score_deductions += 4
            else:
                score_deductions += 2
        
        deducted_score = max(0, 100 - score_deductions)
        # Combine averaged category score with deduction score for a balanced health value
        average_category_score = int(score_sum / len(agent_names))
        final_score = int((average_category_score + deducted_score) / 2)

        # Compile Executive Summary
        executive_summary = (
            f"## Multi-Agent Code Review Report\n\n"
            f"This unified report combines independent audits from **{len(agent_names)} specialized AI agents**.\n"
            f"A total of **{len(merged_issues)} improvements** were identified across all aspects of design, security, and correctness.\n\n"
            + "\n\n".join(summary_blocks)
        )

        return CodeReviewResponse(
            success=True,
            score=final_score,
            summary=executive_summary,
            issues=merged_issues
        )

    async def _run_agent_review(
        self,
        agent_name: str,
        code: str,
        language: Optional[str],
        rules: Optional[List[str]],
        model_provider: str,
        api_key: Optional[str]
    ) -> Dict:
        """
        Sends the code to LLM with the specialized prompt for a specific agent.
        """
        system_prompt = AGENT_PROMPTS[agent_name] + OUTPUT_FORMAT_PROMPT
        
        user_content = f"Language: {language or 'Unknown'}\n"
        if rules:
            user_content += f"Custom Guidelines to Check:\n" + "\n".join(f"- {r}" for r in rules) + "\n"
        user_content += f"Source Code to Review:\n```\n{code}\n```"

        logger.info(f"MultiAgentReview: Launching {agent_name} Agent request...")

        try:
            if model_provider == "gemini":
                # Setup Gemini model
                model = genai.GenerativeModel(
                    model_name="gemini-1.5-flash",
                    system_instruction=system_prompt,
                    generation_config={"response_mime_type": "application/json", "temperature": 0.1},
                    api_key=api_key or self.gemini_key
                )
                response = await model.generate_content_async(user_content)
                raw_json = response.text.strip()
            else:
                # Setup Groq model
                client = AsyncGroq(api_key=api_key or self.groq_key)
                chat_completion = await client.chat.completions.create(
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_content}
                    ],
                    model="llama-3.3-70b-versatile",
                    response_format={"type": "json_object"},
                    temperature=0.1
                )
                raw_json = chat_completion.choices[0].message.content.strip()

            return json.loads(raw_json)

        except Exception as e:
            logger.error(f"MultiAgentReview: {agent_name} Agent failed: {e}")
            # Return empty findings with standard message on error
            return {
                "score": 100,
                "summary": f"Failed to perform review for {agent_name} category.",
                "issues": []
            }

    def _get_mockup_unified_report(self) -> CodeReviewResponse:
        """
        Generates unified report using static mockup findings when API key is missing.
        """
        merged_issues = []
        score_sum = 0
        summary_blocks = []

        for name, mock_res in MOCK_FINDINGS.items():
            score_sum += mock_res["score"]
            summary_blocks.append(f"### {name} Reviewer Summary\n{mock_res['summary']}")
            for issue_data in mock_res["issues"]:
                issue = CodeIssue(
                    line=issue_data.get("line"),
                    severity=issue_data.get("severity"),
                    category=issue_data.get("category"),
                    message=f"[{name} Agent] {issue_data.get('message')}",
                    impact=issue_data.get("impact"),
                    suggestion=issue_data.get("suggestion")
                )
                if hasattr(issue, "agent"):
                    setattr(issue, "agent", name)
                merged_issues.append(issue)

        executive_summary = (
            f"## Multi-Agent Code Review Report (DEMO MODE)\n\n"
            f"No live API keys were supplied. Below are mocked reviews from the independent specialized agents.\n\n"
            + "\n\n".join(summary_blocks)
        )

        # Average score
        final_score = int(score_sum / len(MOCK_FINDINGS))

        return CodeReviewResponse(
            success=True,
            score=final_score,
            summary=executive_summary,
            issues=merged_issues
        )


# Global service instance
multi_agent_service = MultiAgentReviewService()
