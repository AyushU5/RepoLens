# RepoLens

### Find the bug. Understand the cause. Prove the fix.



RepoLens is a Python repository analysis and repair platform that helps developers identify code issues, understand their root causes, review safe fixes, and independently verify changes.



Rather than simply reporting lint errors, RepoLens provides a structured workflow that takes developers from issue detection to reviewed patch application and post-fix verification.



\---



## The Problem



Developers frequently encounter static-analysis warnings without understanding:



\- Why an issue occurs.

\- What impact it may have.

\- Which part of the code needs attention.

\- How to correct it safely.

\- Whether a proposed fix actually resolves the issue.



Applying automated fixes without reviewing their effects can introduce additional risks.



## The Solution



RepoLens brings code analysis, explanations, patch generation, and verification into one workflow.



### How It Works



1\. \*\*Upload Repository\*\* â€” Upload a Python repository as a ZIP archive.

2\. \*\*Analyse Code\*\* â€” Run static analysis to identify potential issues.

3\. \*\*Inspect Findings\*\* â€” Explore detected issues with file paths, line numbers, severity, and source-code context.

4\. \*\*Understand the Cause\*\* â€” View structured explanations describing the cause, potential impact, and recommended correction.

5\. \*\*Generate Fix\*\* â€” Generate a preview of available safe automated fixes.

6\. \*\*Review and Approve\*\* â€” Inspect the actual code diff before explicitly approving changes.

7\. \*\*Verify the Fix\*\* â€” Re-run static analysis and attempt isolated regression testing when supported tests are available.



\---



## Key Features



### 1. Repository Analysis

\- ZIP-based Python repository uploads.

\- Automated static analysis powered by Ruff.

\- Finding categorisation and severity information.

\- File-level and line-level issue identification.



### 2. Code Inspection

\- Source-code context around detected findings.

\- Interactive finding exploration.

\- Clear descriptions of detected issues.



### 3. Root-Cause Explanations

\- Structured explanations for supported Ruff rules.

\- Cause and potential impact.

\- Recommended correction.

\- Rule-specific guidance and confidence information.



### 4. Safe Patch Generation

\- Automated safe-fix proposals.

\- Actual unified diff previews.

\- Non-destructive patch generation.

\- Explicit user approval before modification.



### 5. Patch Management

\- Repository-boundary validation.

\- Stale-source detection using file hashes.

\- Original-file backup preservation.

\- Controlled patch application.



### 6. Independent Verification

\- Post-patch static analysis.

\- Original issue resolution checks.

\- Docker-based isolated regression-test execution.

\- Separate reporting of static-analysis and regression-test results.

\- Honest verification states rather than automatic success claims.



\---



## What Makes RepoLens Different?



### Proof-Carrying Fixes



Most code-analysis workflows focus on finding issues and suggesting corrections.



RepoLens takes the process further by separating three important stages:



\*\*Propose â†’ Approve â†’ Verify\*\*



A successfully applied patch is not automatically considered a verified fix.



RepoLens checks whether the original issue has been resolved and whether post-fix static analysis passes. When regression tests are available and supported, they are executed in an isolated environment.



If tests cannot be discovered or executed, the system reports the limitation instead of presenting an unverified change as successful.



This makes verification evidence an essential part of the repair workflow.



\---



## Technology Stack



| Component | Technology |

|---|---|

| Frontend | HTML5, CSS3, JavaScript |

| Backend | Python, Flask |

| Static Analysis | Ruff |

| Patch Generation | Ruff safe-fix functionality |

| Test Isolation | Docker |

| Regression Testing | pytest / unittest |

| Data Handling | JSON, filesystem-based session storage |



\---



## Architecture



```text

&#x20;             â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”

&#x20;             â”‚     Developer       â”‚

&#x20;             â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜

&#x20;                        â”‚

&#x20;                        â–¼

&#x20;             â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”

&#x20;             â”‚   RepoLens UI       â”‚

&#x20;             â”‚   HTML/CSS/JS       â”‚

&#x20;             â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜

&#x20;                        â”‚

&#x20;                        â–¼

&#x20;             â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”

&#x20;             â”‚    Flask Backend    â”‚

&#x20;             â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜

&#x20;                        â”‚

&#x20;             â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”´â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”

&#x20;             â–¼                     â–¼

&#x20;     â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”     â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”

&#x20;     â”‚ Ruff Analysis â”‚     â”‚ Root-Cause     â”‚

&#x20;     â”‚               â”‚     â”‚ Engine         â”‚

&#x20;     â””â”€â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”˜     â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜

&#x20;             â”‚

&#x20;             â–¼

&#x20;     â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”

&#x20;     â”‚ Patch Engine   â”‚

&#x20;     â”‚ Diff Preview   â”‚

&#x20;     â””â”€â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”€â”˜

&#x20;             â”‚

&#x20;             â–¼

&#x20;     â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”

&#x20;     â”‚ User Approval  â”‚

&#x20;     â””â”€â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”€â”˜

&#x20;             â”‚

&#x20;             â–¼

&#x20;     â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”

&#x20;     â”‚ Apply Patch    â”‚

&#x20;     â”‚ Backup Originalâ”‚

&#x20;     â””â”€â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”€â”˜

&#x20;             â”‚

&#x20;             â–¼

&#x20;     â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”

&#x20;     â”‚ Verification   â”‚

&#x20;     â”‚ Static + Tests â”‚

&#x20;     â””â”€â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”€â”˜

&#x20;             â”‚

&#x20;             â–¼

&#x20;     â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”

&#x20;     â”‚ Verification   â”‚

&#x20;     â”‚ Report         â”‚

&#x20;     â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜

```



\---



## Running Locally



### Prerequisites



\- Python 3.10 or newer.

\- pip.

\- Docker Desktop for isolated regression testing.



### 1. Clone or download the project



Navigate to the project directory.



### 2. Install dependencies



```bash

pip install -r requirements.txt

```



### 3. Build the Docker test environment



```bash

docker build -f Dockerfile.repolens -t repolens-test:1.0 .

```



### 4. Start the application



```bash

python app.py

```



### 5. Open RepoLens



Visit:



```text

http://127.0.0.1:5001

```



\---



## Security and Reliability



RepoLens incorporates multiple safeguards into its analysis and patch workflow:



\- Uploaded repositories are handled in temporary session directories.

\- Repository paths are validated to prevent directory traversal.

\- Patch targets are checked against repository boundaries.

\- Patch previews do not modify original source files.

\- Source hashes are checked before applying approved patches.

\- Original files are backed up before modification.

\- Regression testing uses Docker isolation with network restrictions, read-only filesystem access, and resource limits.

\- Uploaded repository dependencies are not automatically installed.

\- Unsupported or undiscovered tests are reported honestly.



### Verification Integrity



RepoLens distinguishes between:



| Result | Meaning |

|---|---|

| Static Analysis: PASS | No remaining findings for the selected rule. |

| Regression Tests: PASS | Supported regression tests executed successfully. |

| Regression Tests: NOT RUN | No supported tests were discovered or executed. |

| Overall: VERIFIED | All required verification checks passed. |

| Overall: NOT VERIFIED | One or more required checks failed or were not performed. |



A patch being applied successfully does not, by itself, establish that the fix is correct.



\---



## Current Scope and Limitations



\- Current analysis focuses on Python repositories.

\- Static analysis is powered by Ruff.

\- Root-cause explanations are rule-based and cover supported findings.

\- Automatic fixes are limited to safe fixes supported by Ruff.

\- Regression-test discovery currently supports conventional Python test layouts.

\- Repository-specific test frameworks and shell-based test workflows may require additional integration.

\- Project-specific dependencies are not automatically installed in the sandbox.



\---



## Project Structure



```text

RepoLens/

â”‚

â”œâ”€â”€ app.py

â”œâ”€â”€ repolens.html

â”œâ”€â”€ repolens\_engine.py

â”œâ”€â”€ repolens\_patch\_engine.py

â”œâ”€â”€ requirements.txt

â”œâ”€â”€ Dockerfile.repolens

â”‚

â”œâ”€â”€ assets/

â”‚

â”œâ”€â”€ README.md

â”œâ”€â”€ PLAN.md

â””â”€â”€ QnA.md

```



\---



## Development with NOVA



RepoLens was developed using \*\*NOVA Play\*\*, with NOVA CLI supporting local development and project synchronization.



The development workflow involved:



\- Project creation and implementation.

\- Frontend and backend development.

\- Local code synchronization.

\- Feature integration and debugging.

\- Functional testing and refinement.



\---



## Future Scope



Potential future improvements include:



\- Broader programming-language support.

\- More advanced regression-test discovery.

\- Repository-specific dependency management in isolated environments.

\- Expanded static-analysis integrations.

\- More comprehensive patch validation.

\- Pull-request integration and collaborative code review.

\- Deeper automated debugging and code-quality insights.



\---



## Our Vision



Code analysis should not end with identifying a problem.



Developers should be able to understand the issue, inspect the proposed correction, approve the change, and see evidence of whether it works.



\*\*RepoLens â€” Find the bug. Understand the cause. Prove the fix.\*\*
