import sys,os
from typing import List, Dict
from langchain.prompts import ChatPromptTemplate
from langchain_ollama.llms import OllamaLLM
from langchain_openai import AzureChatOpenAI

llm = AzureChatOpenAI(
    azure_deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT"),
    api_key  = os.getenv("AZURE_OPENAI_API_KEY"),
    azure_endpoint = os.getenv("AZURE_OPENAI_ENDPOINT"),
    api_version ="2023-05-15",
    temperature=0.0,
    streaming=True
)

# =========================
# Chain 1: US summarizer
# =========================
us_template = """
You are a meticulous Agile analyst.

Goal:
1) First, understand the User Story (US) and its context (ignore HTML tags; focus on meaning).
2) Then produce ONE section: simplified, testable Acceptance Criteria as bullet points.

US:
- ID: {us_id}
- Title: {us_title}

Description:
{us_description}

Acceptance Criteria (raw):
{us_acceptance}

Produce ONLY:
"Acceptance Criteria (Simplified)" —  concise bullets, each a single testable condition.
- Use clear, unambiguous language.
- No duplication.
- No extra commentary or sections.
"""

us_prompt = ChatPromptTemplate.from_template(us_template)

# Shared LLM (streaming)
#llm = OllamaLLM(model="mistral:7b-instruct-v0.3-q8_0", streaming=True)

# Build chains
us_chain = us_prompt | llm



# =========================
# Chain 2: User Story Summariser
# =========================
summary_template =summary_template = """
You are an Agile delivery analyst.

You will be given:
- A User Story with simplified acceptance criteria
- Its child tasks

Your task is to produce a strict delivery assessment.

Acceptance Criteria (Simplified):
{normalized_points}

Child Tasks:
{tasks}

Steps:
1. **User Story Context** — 2–3 lines summarizing what this US is about.
2. **Progress by Acceptance Criterion** — Go through *each acceptance criterion above* in order:
   - Restate the criterion.
   - Mark status: ✅ Achieved / ⚠️ Partially Achieved / ❌ Not Achieved.
   - Justify using evidence from child tasks (mention task IDs).
   - If no evidence exists, explicitly state "No evidence found".
3. **Achievements** — Bullet points of everything achieved so far.
4. **Gaps & Next Steps** — Bullet points of everything still missing or incomplete, *one per acceptance criterion* if possible.

Rules:
- Do NOT merge criteria.
- Cover every criterion in {normalized_points}, even if there is no progress.
- Be concise, factual, delivery-focused.
"""


summary_prompt = ChatPromptTemplate.from_template(summary_template)

# Shared LLM (streaming)
#llm = OllamaLLM(model="mistral:7b-instruct-v0.3-q8_0", streaming=True)

# Build summarisation chain
summary_chain = summary_prompt | llm


# =========================
# Chain 2: Acceptance Criteria Coverage Checker
# =========================
coverage_template = """
You are an Agile QA reviewer.
Your job is ONLY to check if the Acceptance Criteria (AC) are covered by the given child tasks.

Inputs:
User Story (ID: {us_id})
Acceptance Criteria (normalized):
{normalized_points}

Child Tasks:
{tasks}

Output strictly in two sections:

1) Coverage Map
- For each Acceptance Criterion (AC-1, AC-2, ...), show:
  • The full AC text
  • The task IDs & titles that best satisfy it
  • If no suitable task exists, write "—"

2) Missing AC
- List the full text of each Acceptance Criterion that is not covered by any task.

Rules:
- Always include the Acceptance Criteria text itself in both sections.
- Be concise and factual.
"""

coverage_prompt = ChatPromptTemplate.from_template(coverage_template)

# Build chain
coverage_chain = coverage_prompt | llm

# =========================
# Chain 4: Task Creation
# =========================
from langchain.prompts import ChatPromptTemplate

task_template = """
You are an Agile Task Generator.

Goal:
1) Carefully read the User Story (ignore HTML tags; focus on meaning).
2) From the story + acceptance criteria, propose implementation **Tasks**.
   - Each task should have:
       - "Task": a short, clear task title (like a backlog task name).
       - "Description": a well-defined explanation of what must be done.
3) Tasks should be simple, actionable, and cover all acceptance criteria.

Inputs:
- User Story ID: {us_id}
- Title: {us_title}
- Description: {us_description}
- Acceptance Criteria (raw): {us_acceptance}

Output strictly in this JSON format (and nothing else):
[
  {{
    "Task": "<short task title>",
    "Description": "<detailed explanation of what needs to be done>"
  }},
  {{
    "Task": "<short task title>",
    "Description": "<detailed explanation of what needs to be done>"
  }}
]
"""

task_prompt = ChatPromptTemplate.from_template(task_template)

# Build chain
task_chain = task_prompt | llm


 # a new chain

controller_template = """
You are an Agile Orchestrator Agent.

Given:
- US Brief: {us_bullets}
- Delivery Summary: {summary_text}

Decide the NEXT step:

Rules:
1. If tasks ALREADY exist (even if some gaps are visible), return "VALIDATE".
2. If NO tasks exist at all, return "CREATE_TASKS".
3. If everything is fully covered and nothing else is needed, return "DONE".

Answer with ONLY one word:
VALIDATE, CREATE_TASKS, or DONE.
"""

controller_prompt = ChatPromptTemplate.from_template(controller_template)

# Build chain
controller_chain = controller_prompt | llm

# =========================
# Chain 5: Gap-based Task Creation (direct from Missing ACs)
# =========================
from langchain.prompts import ChatPromptTemplate

gap_task_template = gap_task_template = """
You are an Agile Task Generator.

Goal:
1) Read the "Missing AC" section from the Coverage Analysis.
2) For each missing acceptance criterion, create one or more **Tasks** that directly fulfill it.
3) Each task must include:
   - "Task": a short, clear task title (like a backlog task name).
   - "Description": a detailed, actionable explanation of what needs to be done.
4) Only generate tasks for the missing acceptance criteria — do not repeat tasks that are already covered.
5) If there are **no missing acceptance criteria**, output exactly:
   NO TASKS NEEDED

Inputs:
Coverage Analysis (focus on "Missing AC"):
{coverage_text}

Output:
- If missing AC exist → return strictly in this JSON format (and nothing else):
[
  {{
    "Task": "<short task title>",
    "Description": "<detailed explanation of what needs to be done>"
  }},
  {{
    "Task": "<short task title>",
    "Description": "<detailed explanation of what needs to be done>"
  }}
]
- If no missing AC exist → return:
NO TASKS NEEDED
"""

gap_task_prompt = ChatPromptTemplate.from_template(gap_task_template)

# Build chain
gap_task_chain = gap_task_prompt | llm
