import os
import re
import shutil
import json
import subprocess
from typing import List, Dict, Optional
from backend.models.schemas import StaticFinding, StaticAnalysisResponse
from backend.utils.logger import logger
from backend.utils.zip_handler import get_project_files, SUPPORTED_EXTENSIONS, is_binary_file

class StaticAnalysisService:
    def __init__(self):
        # Detect available CLI linters on the host system path
        self.linters = {
            "pylint": shutil.which("pylint") is not None,
            "bandit": shutil.which("bandit") is not None,
            "eslint": shutil.which("eslint") is not None,
            "cppcheck": shutil.which("cppcheck") is not None,
            "checkstyle": shutil.which("checkstyle") is not None or shutil.which("checkstyle.jar") is not None
        }
        logger.info(f"Detected system linters status: {self.linters}")

    def run_pylint(self, filepath: str, rel_path: str) -> List[StaticFinding]:
        findings = []
        if self.linters["pylint"]:
            try:
                cmd = ["pylint", "--output-format=json", filepath]
                res = subprocess.run(cmd, capture_output=True, text=True)
                # Pylint exits with non-zero on styling issues
                if res.stdout.strip():
                    raw_findings = json.loads(res.stdout)
                    for f in raw_findings:
                        # Severity mapping: convention/refactor -> info, warning -> warning, error/fatal -> error
                        severity = "info"
                        pylint_type = f.get("type", "")
                        if pylint_type in ["warning"]:
                            severity = "warning"
                        elif pylint_type in ["error", "fatal"]:
                            severity = "error"
                        elif pylint_type in ["convention", "refactor"]:
                            severity = "convention"

                        findings.append(StaticFinding(
                            severity=severity,
                            category="style" if pylint_type in ["convention", "refactor"] else "syntax",
                            file=rel_path,
                            line=f.get("line", 1),
                            message=f.get("message", "Pylint check message"),
                            recommendation=f"Refactor according to Pylint rules (Code: {f.get('message-id', 'N/A')})"
                        ))
                    return findings
            except Exception as e:
                logger.warning(f"Pylint execution failed for {filepath}: {e}")

        # Fallback Python Style Linter
        return self._fallback_python_style(filepath, rel_path)

    def run_bandit(self, filepath: str, rel_path: str) -> List[StaticFinding]:
        findings = []
        if self.linters["bandit"]:
            try:
                cmd = ["bandit", "-f", "json", "-q", filepath]
                res = subprocess.run(cmd, capture_output=True, text=True)
                # Bandit returns non-zero if findings exist
                data = json.loads(res.stdout)
                for f in data.get("results", []):
                    findings.append(StaticFinding(
                        severity=f.get("issue_severity", "warning").lower(),
                        category="security",
                        file=rel_path,
                        line=f.get("line_number", 1),
                        message=f.get("issue_text", ""),
                        recommendation=f"Refer to Bandit Rule {f.get('test_id', '')}: {f.get('more_info', 'Refactor code safety')}"
                    ))
                return findings
            except Exception as e:
                logger.warning(f"Bandit execution failed for {filepath}: {e}")

        # Fallback Python Security Linter
        return self._fallback_python_security(filepath, rel_path)

    def run_eslint(self, filepath: str, rel_path: str) -> List[StaticFinding]:
        findings = []
        if self.linters["eslint"]:
            try:
                cmd = ["eslint", "--format=json", filepath]
                res = subprocess.run(cmd, capture_output=True, text=True)
                data = json.loads(res.stdout)
                for file_res in data:
                    for msg in file_res.get("messages", []):
                        severity = "warning" if msg.get("severity", 1) == 1 else "error"
                        findings.append(StaticFinding(
                            severity=severity,
                            category="style" if "style" in msg.get("ruleId", "") else "syntax",
                            file=rel_path,
                            line=msg.get("line", 1),
                            message=msg.get("message", ""),
                            recommendation=f"Resolve ESLint rule violation: {msg.get('ruleId', 'General JS issue')}"
                        ))
                return findings
            except Exception as e:
                logger.warning(f"ESLint execution failed for {filepath}: {e}")

        # Fallback JS Linter
        return self._fallback_js_linter(filepath, rel_path)

    def run_checkstyle(self, filepath: str, rel_path: str) -> List[StaticFinding]:
        # Stub wrapper for Checkstyle CLI/Jar or fallback
        # Real invocation involves parsing XML from: java -jar checkstyle.jar -c /sun_checks.xml File.java
        return self._fallback_java_linter(filepath, rel_path)

    def run_cppcheck(self, filepath: str, rel_path: str) -> List[StaticFinding]:
        findings = []
        if self.linters["cppcheck"]:
            try:
                cmd = ["cppcheck", "--enable=all", "--xml", filepath]
                res = subprocess.run(cmd, capture_output=True, text=True)
                # Cppcheck outputs XML on stderr
                xml_out = res.stderr
                # Basic parsing for XML errors
                error_pattern = re.compile(r'<error id="([^"]+)" severity="([^"]+)" msg="([^"]+)" verbose="([^"]+)" line="(\d+)"')
                for match in error_pattern.finditer(xml_out):
                    findings.append(StaticFinding(
                        severity=match.group(2),
                        category="safety" if match.group(2) in ["error", "warning"] else "style",
                        file=rel_path,
                        line=int(match.group(5)),
                        message=match.group(3),
                        recommendation=f"C++ check advice: {match.group(4)}"
                    ))
                return findings
            except Exception as e:
                logger.warning(f"Cppcheck execution failed for {filepath}: {e}")

        # Fallback C++ Linter
        return self._fallback_cpp_linter(filepath, rel_path)

    # --- Fallback Checkers (Regex & Style analysis) ---

    def _fallback_python_style(self, filepath: str, rel_path: str) -> List[StaticFinding]:
        findings = []
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()

            for idx, line in enumerate(lines, 1):
                clean_line = line.strip()
                # 1. Line length check
                if len(line) > 100:
                    findings.append(StaticFinding(
                        severity="convention",
                        category="style",
                        file=rel_path,
                        line=idx,
                        message="Line exceeds 100 characters in length.",
                        recommendation="Break down the long statements into multiple lines or shorten variable names."
                    ))
                # 2. Bad naming syntax inside function declarations
                if clean_line.startswith("def "):
                    func_match = re.match(r"def\s+([a-zA-Z0-9_]+)\(", clean_line)
                    if func_match:
                        func_name = func_match.group(1)
                        if not re.match(r"^[a-z_][a-z0-9_]*$", func_name):
                            findings.append(StaticFinding(
                                severity="convention",
                                category="style",
                                file=rel_path,
                                line=idx,
                                message=f"Function name '{func_name}' is not snake_case.",
                                recommendation=f"Rename the function to match PEP8 guidelines (e.g. {func_name.lower()})."
                            ))
        except Exception as e:
            logger.error(f"Fallback python style check failed: {e}")
        return findings

    def _fallback_python_security(self, filepath: str, rel_path: str) -> List[StaticFinding]:
        findings = []
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
            lines = content.splitlines()

            # 1. Check for eval/exec calls
            eval_pattern = re.compile(r"\b(eval|exec)\b\s*\(")
            for idx, line in enumerate(lines, 1):
                if eval_pattern.search(line):
                    findings.append(StaticFinding(
                        severity="warning",
                        category="security",
                        file=rel_path,
                        line=idx,
                        message="Use of potentially unsafe built-in function 'eval' or 'exec'.",
                        recommendation="Avoid running dynamic strings as python code. Use safer alternatives like ast.literal_eval."
                    ))

            # 2. Check for shell=True in subprocess
            shell_pattern = re.compile(r"shell\s*=\s*True")
            for idx, line in enumerate(lines, 1):
                if shell_pattern.search(line) and "subprocess" in line:
                    findings.append(StaticFinding(
                        severity="error",
                        category="security",
                        file=rel_path,
                        line=idx,
                        message="Subprocess call with shell=True can lead to shell injection vulnerabilities.",
                        recommendation="Set shell=False and pass arguments as a list of strings instead."
                    ))

            # 3. Check for hardcoded secrets
            secret_pattern = re.compile(r"\b(password|secret|api_key|token)\b\s*=\s*['\"][^'\"]{4,}['\"]", re.IGNORECASE)
            for idx, line in enumerate(lines, 1):
                if secret_pattern.search(line):
                    findings.append(StaticFinding(
                        severity="warning",
                        category="security",
                        file=rel_path,
                        line=idx,
                        message="Potential hardcoded sensitive variable or credential detected.",
                        recommendation="Load passwords, tokens, and credentials from environment variables using os.getenv()."
                    ))
        except Exception as e:
            logger.error(f"Fallback python security check failed: {e}")
        return findings

    def _fallback_js_linter(self, filepath: str, rel_path: str) -> List[StaticFinding]:
        findings = []
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()

            for idx, line in enumerate(lines, 1):
                clean_line = line.strip()
                # 1. Use of var
                if re.search(r"\bvar\b\s+", clean_line):
                    findings.append(StaticFinding(
                        severity="warning",
                        category="style",
                        file=rel_path,
                        line=idx,
                        message="Avoid using 'var' for variable declaration.",
                        recommendation="Replace 'var' with block-scoped 'let' or 'const'."
                    ))
                # 2. Use of == instead of ===
                if "==" in clean_line and "===" not in clean_line and "!==" not in clean_line and "!=" not in clean_line:
                    findings.append(StaticFinding(
                        severity="info",
                        category="syntax",
                        file=rel_path,
                        line=idx,
                        message="Use of loose comparison '==' instead of strict comparison '==='.",
                        recommendation="Switch to '===' comparison to prevent type coercion issues."
                    ))
                # 3. Unsafe eval inside Javascript
                if "eval(" in clean_line:
                    findings.append(StaticFinding(
                        severity="error",
                        category="security",
                        file=rel_path,
                        line=idx,
                        message="Unsafe JavaScript eval() call.",
                        recommendation="Avoid execution of arbitrary strings. Parse JSON using JSON.parse()."
                    ))
        except Exception as e:
            logger.error(f"Fallback JS check failed: {e}")
        return findings

    def _fallback_java_linter(self, filepath: str, rel_path: str) -> List[StaticFinding]:
        findings = []
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()

            for idx, line in enumerate(lines, 1):
                clean_line = line.strip()
                # 1. Checkstyle style: braces in same line
                if clean_line == "{":
                    findings.append(StaticFinding(
                        severity="convention",
                        category="style",
                        file=rel_path,
                        line=idx,
                        message="Opening curly brace '{' should be placed on the previous line.",
                        recommendation="Relocate the opening brace to match standard Java style layouts."
                    ))
                # 2. Print statements instead of logging
                if "System.out.print" in clean_line:
                    findings.append(StaticFinding(
                        severity="warning",
                        category="style",
                        file=rel_path,
                        line=idx,
                        message="Use of System.out.println() instead of logger output.",
                        recommendation="Configure a Logger (e.g. SLF4J, Log4j) to manage console statements."
                    ))
        except Exception as e:
            logger.error(f"Fallback Java check failed: {e}")
        return findings

    def _fallback_cpp_linter(self, filepath: str, rel_path: str) -> List[StaticFinding]:
        findings = []
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()

            for idx, line in enumerate(lines, 1):
                clean_line = line.strip()
                # 1. Unsafe strings functions
                if re.search(r"\b(strcpy|sprintf|strcat)\b", clean_line):
                    findings.append(StaticFinding(
                        severity="error",
                        category="security",
                        file=rel_path,
                        line=idx,
                        message=f"Potentially unsafe buffer manipulation function call.",
                        recommendation="Replace with bounded size functions such as strncpy or snprintf."
                    ))
                # 2. Use of raw pointers instead of smart ones
                if re.search(r"\bnew\b\s+[a-zA-Z0-9_]+", clean_line) and "std::" not in clean_line:
                    findings.append(StaticFinding(
                        severity="warning",
                        category="safety",
                        file=rel_path,
                        line=idx,
                        message="Manual memory allocation via 'new' detected.",
                        recommendation="Utilize modern smart pointers (std::unique_ptr, std::shared_ptr) to automate memory cleanup."
                    ))
        except Exception as e:
            logger.error(f"Fallback C++ check failed: {e}")
        return findings

    def _fallback_csharp_linter(self, filepath: str, rel_path: str) -> List[StaticFinding]:
        findings = []
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()
            for idx, line in enumerate(lines, 1):
                clean_line = line.strip()
                if len(line) > 100:
                    findings.append(StaticFinding(
                        severity="convention", category="style", file=rel_path, line=idx,
                        message="Line exceeds 100 characters in length.",
                        recommendation="Break down statement or shorten variable names."
                    ))
                if re.search(r"\b(password|secret|token|api_key)\b\s*=\s*['\"][^'\"]{4,}['\"]", clean_line, re.I):
                    findings.append(StaticFinding(
                        severity="warning", category="security", file=rel_path, line=idx,
                        message="Potential hardcoded credential or secret detected.",
                        recommendation="Retrieve credentials from configuration settings or environment variables."
                    ))
                if re.search(r"\bclass\s+[a-z][a-zA-Z0-9_]*", clean_line):
                    findings.append(StaticFinding(
                        severity="convention", category="style", file=rel_path, line=idx,
                        message="C# Class names should start with an uppercase letter (PascalCase).",
                        recommendation="Rename class definition to PascalCase standard."
                    ))
                if "unsafe" in clean_line and not clean_line.startswith("//"):
                    findings.append(StaticFinding(
                        severity="warning", category="security", file=rel_path, line=idx,
                        message="Use of 'unsafe' pointer context blocks can introduce stability and security risks.",
                        recommendation="Avoid unsafe code constructs unless absolutely necessary for low-level performance."
                    ))
                if "CommandText" in clean_line and "+" in clean_line:
                    findings.append(StaticFinding(
                        severity="error", category="security", file=rel_path, line=idx,
                        message="SQL string concatenation detected. Risk of SQL injection.",
                        recommendation="Use parameterized commands or ORM parameters instead."
                    ))
        except Exception as e:
            logger.error(f"Fallback C# linter failed: {e}")
        return findings

    def _fallback_php_linter(self, filepath: str, rel_path: str) -> List[StaticFinding]:
        findings = []
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()
            for idx, line in enumerate(lines, 1):
                clean_line = line.strip()
                if "eval(" in clean_line:
                    findings.append(StaticFinding(
                        severity="error", category="security", file=rel_path, line=idx,
                        message="Unsafe execution of PHP code via eval() function.",
                        recommendation="Avoid eval() function entirely. Refactor logic using safe constructs."
                    ))
                if re.search(r"\b(echo|print)\b.*\$(?:_GET|_POST|_REQUEST|_COOKIE)\b", clean_line, re.I):
                    findings.append(StaticFinding(
                        severity="error", category="security", file=rel_path, line=idx,
                        message="Direct output of unvalidated HTTP request input can lead to Cross-Site Scripting (XSS).",
                        recommendation="Wrap HTTP request variables with htmlspecialchars() before rendering."
                    ))
                if re.search(r"\b(md5|sha1)\b\s*\(", clean_line):
                    findings.append(StaticFinding(
                        severity="warning", category="security", file=rel_path, line=idx,
                        message="Use of cryptographically weak hash algorithm (MD5/SHA1).",
                        recommendation="Switch to secure password hashing mechanisms like password_hash() with bcrypt."
                    ))
                if re.search(r"\b(password|secret|token|api_key)\b\s*=\s*['\"][^'\"]{4,}['\"]", clean_line, re.I):
                    findings.append(StaticFinding(
                        severity="warning", category="security", file=rel_path, line=idx,
                        message="Potential hardcoded credential or secret detected.",
                        recommendation="Store secrets inside external configuration files or environment parameters."
                    ))
                if re.search(r"\b(query|exec)\b.*(SELECT|INSERT|UPDATE|DELETE).*\$", clean_line, re.I):
                    findings.append(StaticFinding(
                        severity="error", category="security", file=rel_path, line=idx,
                        message="Potential SQL Injection risk via raw query string concatenation.",
                        recommendation="Use prepared statements with parameterized binds instead."
                    ))
        except Exception as e:
            logger.error(f"Fallback PHP linter failed: {e}")
        return findings

    def _fallback_go_linter(self, filepath: str, rel_path: str) -> List[StaticFinding]:
        findings = []
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()
            for idx, line in enumerate(lines, 1):
                clean_line = line.strip()
                if "panic(" in clean_line and "recover()" not in clean_line:
                    findings.append(StaticFinding(
                        severity="warning", category="syntax", file=rel_path, line=idx,
                        message="Use of panic() bypasses standard error return handling.",
                        recommendation="Return explicit error variables instead of triggering panic exceptions."
                    ))
                if re.search(r"\b(password|secret|token|api_key)\b\s*:=\s*['\"][^'\"]{4,}['\"]", clean_line, re.I) or re.search(r"\b(password|secret|token|api_key)\b\s*=\s*['\"][^'\"]{4,}['\"]", clean_line, re.I):
                    findings.append(StaticFinding(
                        severity="warning", category="security", file=rel_path, line=idx,
                        message="Potential hardcoded credential or secret detected.",
                        recommendation="Load secrets from environment parameters or config files."
                    ))
                if re.search(r"\b_\b\s*,\s*_\s*:=\s*", clean_line):
                    findings.append(StaticFinding(
                        severity="convention", category="style", file=rel_path, line=idx,
                        message="Explicit ignore of multiple error variable returns.",
                        recommendation="Check returned error flags explicitly instead of discarding them."
                    ))
        except Exception as e:
            logger.error(f"Fallback Go linter failed: {e}")
        return findings

    def _fallback_rust_linter(self, filepath: str, rel_path: str) -> List[StaticFinding]:
        findings = []
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()
            for idx, line in enumerate(lines, 1):
                clean_line = line.strip()
                if ".unwrap()" in clean_line:
                    findings.append(StaticFinding(
                        severity="warning", category="syntax", file=rel_path, line=idx,
                        message="Forced result unwrapping via unwrap() can trigger panic crashes at runtime.",
                        recommendation="Handle errors safely using match statements, pattern binds, or expect() messages."
                    ))
                if "unsafe {" in clean_line:
                    findings.append(StaticFinding(
                        severity="warning", category="security", file=rel_path, line=idx,
                        message="Bypassing Rust compiler safety checks via unsafe pointer manipulation blocks.",
                        recommendation="Avoid unsafe logic structures unless interfacing with C APIs or extreme performance requirements."
                    ))
                if re.search(r"\b(password|secret|token|api_key)\b.*\s*=\s*['\"][^'\"]{4,}['\"]", clean_line, re.I):
                    findings.append(StaticFinding(
                        severity="warning", category="security", file=rel_path, line=idx,
                        message="Potential hardcoded credential or secret detected.",
                        recommendation="Use env vars or keyring structures to load secrets."
                    ))
        except Exception as e:
            logger.error(f"Fallback Rust linter failed: {e}")
        return findings

    def _fallback_kotlin_linter(self, filepath: str, rel_path: str) -> List[StaticFinding]:
        findings = []
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()
            for idx, line in enumerate(lines, 1):
                clean_line = line.strip()
                if "!!" in clean_line:
                    findings.append(StaticFinding(
                        severity="warning", category="syntax", file=rel_path, line=idx,
                        message="Forced non-null assertion operator '!!' bypasses safety, risking NullPointerExceptions.",
                        recommendation="Use safe checks (?.let) or null fallback operators (?:)."
                    ))
                if "System.out.print" in clean_line:
                    findings.append(StaticFinding(
                        severity="convention", category="style", file=rel_path, line=idx,
                        message="Standard console streams utilized instead of SLF4J loggers.",
                        recommendation="Replace System.out prints with standard Logback or Log4j parameters."
                    ))
                if re.search(r"\b(password|secret|token|api_key)\b.*\s*=\s*['\"][^'\"]{4,}['\"]", clean_line, re.I):
                    findings.append(StaticFinding(
                        severity="warning", category="security", file=rel_path, line=idx,
                        message="Potential hardcoded credential or secret detected.",
                        recommendation="Extract credentials into resources/properties config files."
                    ))
        except Exception as e:
            logger.error(f"Fallback Kotlin linter failed: {e}")
        return findings

    def _fallback_swift_linter(self, filepath: str, rel_path: str) -> List[StaticFinding]:
        findings = []
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()
            for idx, line in enumerate(lines, 1):
                clean_line = line.strip()
                if "!" in clean_line and not clean_line.startswith("//") and not "==" in clean_line and not "!=" in clean_line:
                    if re.search(r"[a-zA-Z0-9_]+!", clean_line) or "as!" in clean_line:
                        findings.append(StaticFinding(
                            severity="warning", category="syntax", file=rel_path, line=idx,
                            message="Forced unwrapping or forced casting can cause immediate runtime crashes if nil.",
                            recommendation="Refactor using optional binding guards ('if let', 'guard let') or default fallbacks ('??')."
                        ))
                if "print(" in clean_line:
                    findings.append(StaticFinding(
                        severity="convention", category="style", file=rel_path, line=idx,
                        message="Use of print() for logging purposes in production systems.",
                        recommendation="Replace print statements with unified OSLog or unified logging framework implementations."
                    ))
                if re.search(r"\b(password|secret|token|api_key)\b.*\s*=\s*['\"][^'\"]{4,}['\"]", clean_line, re.I):
                    findings.append(StaticFinding(
                        severity="warning", category="security", file=rel_path, line=idx,
                        message="Potential hardcoded credential or secret detected.",
                        recommendation="Use Keychain storage services or configure environment variables."
                    ))
        except Exception as e:
            logger.error(f"Fallback Swift linter failed: {e}")
        return findings

    def _fallback_html_linter(self, filepath: str, rel_path: str) -> List[StaticFinding]:
        findings = []
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()
            for idx, line in enumerate(lines, 1):
                clean_line = line.strip()
                if 'style="' in clean_line or "style='" in clean_line:
                    findings.append(StaticFinding(
                        severity="convention", category="style", file=rel_path, line=idx,
                        message="Inline styling properties detected.",
                        recommendation="Move style specifications into a separate stylesheet (.css) class."
                    ))
                if "<img" in clean_line and "alt=" not in clean_line:
                    findings.append(StaticFinding(
                        severity="warning", category="style", file=rel_path, line=idx,
                        message="Image element lacks an descriptive alt attribute.",
                        recommendation="Add an alt text tag to satisfy web accessibility (a11y) rules."
                    ))
                if re.search(r"on(?:click|onload|onsubmit|onchange)\s*=", clean_line, re.I):
                    findings.append(StaticFinding(
                        severity="warning", category="security", file=rel_path, line=idx,
                        message="Inline event listener handlers detected.",
                        recommendation="Refactor event handling inside external JS scripts using addEventListener()."
                    ))
                if "<input" in clean_line and "id=" not in clean_line:
                    findings.append(StaticFinding(
                        severity="convention", category="style", file=rel_path, line=idx,
                        message="Form input element is missing an identifier id property.",
                        recommendation="Add a unique id attribute to support screen reader label associations."
                    ))
        except Exception as e:
            logger.error(f"Fallback HTML linter failed: {e}")
        return findings

    def _fallback_css_linter(self, filepath: str, rel_path: str) -> List[StaticFinding]:
        findings = []
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()
            for idx, line in enumerate(lines, 1):
                clean_line = line.strip()
                if "!important" in clean_line:
                    findings.append(StaticFinding(
                        severity="convention", category="style", file=rel_path, line=idx,
                        message="Overriding stylesheet cascade using '!important' marker.",
                        recommendation="Restructure specificity or inheritance rather than forcing overrides."
                    ))
                if clean_line.endswith("{}"):
                    findings.append(StaticFinding(
                        severity="convention", category="style", file=rel_path, line=idx,
                        message="Empty CSS declaration block detected.",
                        recommendation="Remove empty selector definitions from stylesheets."
                    ))
        except Exception as e:
            logger.error(f"Fallback CSS linter failed: {e}")
        return findings

    def _fallback_sql_linter(self, filepath: str, rel_path: str) -> List[StaticFinding]:
        findings = []
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()
            for idx, line in enumerate(lines, 1):
                clean_line = line.strip()
                if re.search(r"\bSELECT\s+\*\s+\bFROM", clean_line, re.I):
                    findings.append(StaticFinding(
                        severity="convention", category="style", file=rel_path, line=idx,
                        message="Unbounded table query using wildcard 'SELECT *'.",
                        recommendation="Query only necessary column fields to optimize index scans and reduce network payloads."
                    ))
                if (re.search(r"\bDELETE\s+FROM", clean_line, re.I) or re.search(r"\bUPDATE\b", clean_line, re.I)) and "where" not in clean_line.lower():
                    findings.append(StaticFinding(
                        severity="error", category="security", file=rel_path, line=idx,
                        message="SQL data modification statement without WHERE filter clause constraint.",
                        recommendation="Ensure WHERE conditions are specified to avoid catastrophic complete table sweeps."
                    ))
        except Exception as e:
            logger.error(f"Fallback SQL linter failed: {e}")
        return findings

    def _fallback_json_linter(self, filepath: str, rel_path: str) -> List[StaticFinding]:
        findings = []
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
            if content.strip():
                try:
                    json.loads(content)
                except json.JSONDecodeError as de:
                    findings.append(StaticFinding(
                        severity="error", category="syntax", file=rel_path, line=de.lineno,
                        message=f"JSON formatting validation syntax error: {de.msg}",
                        recommendation="Resolve JSON formatting errors and verify balance tags."
                    ))
        except Exception as e:
            logger.error(f"Fallback JSON linter failed: {e}")
        return findings

    def _fallback_yaml_linter(self, filepath: str, rel_path: str) -> List[StaticFinding]:
        findings = []
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()
            for idx, line in enumerate(lines, 1):
                if "\t" in line:
                    findings.append(StaticFinding(
                        severity="error", category="syntax", file=rel_path, line=idx,
                        message="Tab characters detected inside YAML spacing indentation.",
                        recommendation="Convert tab indentations to spaces (YAML standard dictates space-based indentations)."
                    ))
        except Exception as e:
            logger.error(f"Fallback YAML linter failed: {e}")
        return findings

    def _fallback_generic_linter(self, filepath: str, rel_path: str) -> List[StaticFinding]:
        findings = []
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()
            for idx, line in enumerate(lines, 1):
                clean_line = line.strip()
                if len(line) > 120:
                    findings.append(StaticFinding(
                        severity="convention", category="style", file=rel_path, line=idx,
                        message="Line exceeds maximum 120 characters width.",
                        recommendation="Format line statements or split statements across multiple rows."
                    ))
                if re.search(r"\b(TODO|FIXME|BUG)\b", clean_line):
                    findings.append(StaticFinding(
                        severity="info", category="complexity", file=rel_path, line=idx,
                        message=f"Code debt marker '{re.search(r'\\b(TODO|FIXME|BUG)\\b', clean_line).group(0)}' left unresolved.",
                        recommendation="Resolve outstanding code actions and remove the placeholder comment tag."
                    ))
                if re.search(r"\b(password|secret|token|api_key)\b.*\s*=\s*['\"][^'\"]{4,}['\"]", clean_line, re.I):
                    findings.append(StaticFinding(
                        severity="warning", category="security", file=rel_path, line=idx,
                        message="Potential hardcoded credential or secret detected.",
                        recommendation="Load secrets from environment variables or secure credential storage."
                    ))
        except Exception as e:
            logger.error(f"Fallback generic linter failed: {e}")
        return findings

    # --- Core static scanner endpoint orchestrator ---

    def analyze_path(self, target_path: str) -> StaticAnalysisResponse:
        """
        Scans all supported files in target_path and runs linters or fallbacks,
        aggregating all results into one unified normalized report.
        """
        logger.info(f"Running static analysis on: {target_path}")
        if not os.path.exists(target_path):
            return StaticAnalysisResponse(
                success=False,
                findings=[],
                summary="",
                error="Target directory or file path does not exist."
            )

        # Build list of files to evaluate
        files_to_scan = []
        if os.path.isfile(target_path):
            _, ext = os.path.splitext(target_path)
            if ext.lower() in SUPPORTED_EXTENSIONS or not is_binary_file(target_path):
                files_to_scan.append(target_path)
            base_dir = os.path.dirname(target_path)
        else:
            base_dir = target_path
            files_to_scan = get_project_files(target_path)

        # Optimization: calculate total lines of code to analyze
        total_lines = 0
        for filepath in files_to_scan:
            # Skip checking line count for large files over 1MB
            if os.path.getsize(filepath) > 1024 * 1024:
                continue
            try:
                with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                    total_lines += sum(1 for _ in f)
            except Exception:
                pass

        # If repo contains over 100 files or 40k lines of code, trigger fallback scanners
        use_fallback_only = len(files_to_scan) > 100 or total_lines > 40000
        if use_fallback_only:
            logger.info(f"Large repository optimization triggered: {len(files_to_scan)} files, {total_lines} lines. Running fast in-memory checkers.")

        all_findings: List[StaticFinding] = []
        
        for file in files_to_scan:
            rel_path = os.path.relpath(file, base_dir).replace("\\", "/")
            _, ext = os.path.splitext(file)
            ext = ext.lower()

            logger.debug(f"Linting file {rel_path} with ext {ext}")

            # Performance: skip files larger than 1MB
            if os.path.getsize(file) > 1024 * 1024:
                logger.warning(f"StaticAnalysisService: Skipping large file {rel_path} (>1MB) to optimize memory.")
                all_findings.append(StaticFinding(
                    severity="warning",
                    category="performance",
                    file=rel_path,
                    line=1,
                    message="File size exceeds 1MB threshold limit. Skipping static code review checks to optimize system performance.",
                    recommendation="Optimize file size, split module contents, or exclude build outputs/assets from the scan repository."
                ))
                continue

            if ext == ".py":
                if use_fallback_only or not self.linters["pylint"]:
                    all_findings.extend(self._fallback_python_style(file, rel_path))
                else:
                    all_findings.extend(self.run_pylint(file, rel_path))
                
                if use_fallback_only or not self.linters["bandit"]:
                    all_findings.extend(self._fallback_python_security(file, rel_path))
                else:
                    all_findings.extend(self.run_bandit(file, rel_path))
                    
            elif ext in [".js", ".ts"]:
                if use_fallback_only or not self.linters["eslint"]:
                    all_findings.extend(self._fallback_js_linter(file, rel_path))
                else:
                    all_findings.extend(self.run_eslint(file, rel_path))
                    
            elif ext == ".java":
                all_findings.extend(self.run_checkstyle(file, rel_path))
            elif ext in [".cpp", ".c", ".h"]:
                if use_fallback_only or not self.linters["cppcheck"]:
                    all_findings.extend(self._fallback_cpp_linter(file, rel_path))
                else:
                    all_findings.extend(self.run_cppcheck(file, rel_path))
            elif ext == ".cs":
                all_findings.extend(self._fallback_csharp_linter(file, rel_path))
            elif ext == ".php":
                all_findings.extend(self._fallback_php_linter(file, rel_path))
            elif ext == ".go":
                all_findings.extend(self._fallback_go_linter(file, rel_path))
            elif ext == ".rs":
                all_findings.extend(self._fallback_rust_linter(file, rel_path))
            elif ext == ".kt":
                all_findings.extend(self._fallback_kotlin_linter(file, rel_path))
            elif ext == ".swift":
                all_findings.extend(self._fallback_swift_linter(file, rel_path))
            elif ext in [".html", ".htm"]:
                all_findings.extend(self._fallback_html_linter(file, rel_path))
            elif ext == ".css":
                all_findings.extend(self._fallback_css_linter(file, rel_path))
            elif ext == ".sql":
                all_findings.extend(self._fallback_sql_linter(file, rel_path))
            elif ext == ".json":
                all_findings.extend(self._fallback_json_linter(file, rel_path))
            elif ext in [".yaml", ".yml"]:
                all_findings.extend(self._fallback_yaml_linter(file, rel_path))
            else:
                # Unknown file type fallback linter
                all_findings.extend(self._fallback_generic_linter(file, rel_path))

        # Sort findings by file and then line number
        all_findings.sort(key=lambda x: (x.file, x.line))

        # Formulate summary
        errors_count = sum(1 for f in all_findings if f.severity.lower() == "error")
        warns_count = sum(1 for f in all_findings if f.severity.lower() == "warning")
        others_count = len(all_findings) - errors_count - warns_count
        
        summary_text = (
            f"Static scan completed across {len(files_to_scan)} files. "
            f"Identified {len(all_findings)} issues ({errors_count} errors, {warns_count} warnings, {others_count} others)."
        )

        return StaticAnalysisResponse(
            success=True,
            findings=all_findings,
            summary=summary_text
        )

# Global instance
static_analysis_service = StaticAnalysisService()
