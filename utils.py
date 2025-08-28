import requests
import json
from bs4 import BeautifulSoup
import uuid
import streamlit as st
from auth import ORG, PROJECT, TEAM, API, H
from chains import us_chain, summary_chain,coverage_chain,task_chain

def clean_html(raw_html: str) -> str:
    """Convert HTML to readable text with bullets and line breaks."""
    if not raw_html or raw_html == "N/A":
        return "N/A"
    soup = BeautifulSoup(raw_html, "html.parser")
    for li in soup.find_all("li"):
        li.insert_before("• ")
        li.append("\n")
    text = soup.get_text(separator="\n", strip=True)
    return text

def get_iteration_id(iter_name: str | None = None, timeframe: str = "current"):
    url = f"{ORG}/{PROJECT}/{TEAM}/_apis/work/teamsettings/iterations?api-version={API}"
    r = requests.get(url, headers=H); r.raise_for_status()
    items = r.json().get("value", [])
    if iter_name:
        for it in items:
            if it["name"].strip().lower() == iter_name.strip().lower():
                return it["id"], it
        raise ValueError(f"Iteration '{iter_name}' not found.")
    for it in items:
        if it["attributes"].get("timeFrame", "").lower() == timeframe.lower():
            return it["id"], it
    raise ValueError(f"No iteration found for timeframe '{timeframe}'.")

def get_iteration_work_item_ids(iteration_id: str):
    url = f"{ORG}/{PROJECT}/{TEAM}/_apis/work/teamsettings/iterations/{iteration_id}/workitems?api-version={API}"
    r = requests.get(url, headers=H); r.raise_for_status()
    rels = r.json().get("workItemRelations", [])
    return [rel["target"]["id"] for rel in rels if "target" in rel]

def get_work_items(ids: list[int]):
    if not ids: 
        return []
    ids_csv = ",".join(map(str, ids[:200]))
    url = f"{ORG}/{PROJECT}/_apis/wit/workitems?ids={ids_csv}&$expand=relations&api-version=7.1-preview.3"
    r = requests.get(url, headers=H); r.raise_for_status()
    return r.json().get("value", [])

def get_work_item_comments(work_item_id: int):
    """Fetch simplified comments for a given work item ID"""
    url = f"{ORG}/{PROJECT}/_apis/wit/workItems/{work_item_id}/comments?api-version=7.1-preview.3"
    r = requests.get(url, headers=H)
    r.raise_for_status()
    comments_data = r.json().get("comments", [])

    simplified_comments = []
    for c in comments_data:
        created_by = c.get("createdBy", {}).get("displayName", "N/A")
        created_date = c.get("createdDate", "N/A")
        html_text = c.get("text", "")
        plain_text = BeautifulSoup(html_text, "html.parser").get_text(strip=True)
        simplified_comments.append({
            "CreatedBy": created_by,
            "Text": plain_text,
            "CreatedDate": created_date
        })

    # Sort comments by CreatedDate
    simplified_comments.sort(key=lambda x: x["CreatedDate"])
    return simplified_comments

def get_child_tasks(parent_id: int, all_items: list[dict]) -> list[dict]:
    """
    Given a parent work item ID, return all child tasks with important details.
    """
    children = []
    for wi in all_items:
        if wi["fields"].get("System.Parent") == parent_id and wi["fields"].get("System.WorkItemType") == "Task":
            f = wi["fields"]

            comments = get_work_item_comments(wi["id"])

            task_data = {
                "id": wi["id"],
                "parentId": parent_id,
                "State": f.get("System.State", "N/A"),
                "CreatedDate": f.get("System.CreatedDate", "N/A"),
                "CreatedBy": (
                    f.get("System.CreatedBy", {}).get("displayName", "N/A")
                    if isinstance(f.get("System.CreatedBy"), dict)
                    else f.get("System.CreatedBy", "N/A")
                ),
                "Title": f.get("System.Title", "N/A"),
                "Description": f.get("System.Description", "N/A"),
                "Comments": comments
            }

            children.append(task_data)

    return children

def build_us_inputs(user_stories: list[dict], target_id: str | int) -> dict:
    """
    From the aggregated user_stories list, find the US by id and
    return the dict expected by the 'User Story Analysis (Bullets)' chain.
    """
    target_id = str(target_id)
    us = next((u for u in user_stories if str(u.get("id")) == target_id), None)
    if not us:
        raise ValueError(f"User Story with id {target_id} not found in user_stories")

    return {
        "us_id": us.get("id"),
        "us_title": us.get("US_Title", ""),
        "us_description": us.get("Description", ""),
        "us_acceptance": us.get("AcceptanceCriteria", "")
    }

def build_task_inputs(child_tasks: list[dict]) -> list[dict]:
    """
    Normalize child task data into a clean format for LLM input.
    Each task will contain:
      - Task ID
      - Parent ID
      - Title
      - Created By
      - Description
      - State
      - Created Date
      - Comments (list of dicts: CreatedBy, Text, CreatedDate)
    """
    formatted_tasks = []
    for task in child_tasks:
        formatted_task = {
            "task_id": task.get("id"),
            "parent_id": task.get("parentId"),
            "title": task.get("Title", ""),
            "created_by": task.get("CreatedBy", ""),
            "description": task.get("Description", ""),
            "state": task.get("State", ""),
            "created_date": task.get("CreatedDate", ""),
            "comments": [
                {
                    "created_by": c.get("CreatedBy", ""),
                    "text": c.get("Text", ""),
                    "created_date": c.get("CreatedDate", "")
                }
                for c in task.get("Comments", [])
            ]
        }
        formatted_tasks.append(formatted_task)
    return formatted_tasks

def build_task_text(child_tasks: list[dict]) -> str:
    """
    Create a readable string representation of all tasks for LLM input.
    """
    lines = []
    for t in child_tasks:
        lines.append(f"Task ID: {t['task_id']}")
        lines.append(f"Parent ID: {t['parent_id']}")
        lines.append(f"Title: {t['title']}")
        lines.append(f"Created By: {t['created_by']}")
        lines.append(f"State: {t['state']}")
        lines.append(f"Created Date: {t['created_date']}")
        lines.append(f"Description: {t['description']}")
        if t["comments"]:
            lines.append("Comments:")
            for c in t["comments"]:
                lines.append(f"  - {c['created_by']} ({c['created_date']}): {c['text']}")
        else:
            lines.append("Comments: None")
        lines.append("=" * 50)
    return "\n".join(lines)

def build_task_inputs_AC(child_tasks: list[dict]) -> list[dict]:
    """
    Normalize child task data into a clean format for LLM input.
    Each task will contain:
      - Task ID
      - Parent ID
      - Title
      - Created By
      - Description
      - State
      - Created Date
    """
    formatted_tasks = []
    for task in child_tasks:
        formatted_task = {
            "task_id": task.get("id"),
            "parent_id": task.get("parentId"),
            "title": task.get("Title", ""),
            "created_by": task.get("CreatedBy", ""),
            "description": task.get("Description", ""),
            "state": task.get("State", ""),
            "created_date": task.get("CreatedDate", "")
        }
        formatted_tasks.append(formatted_task)
    return formatted_tasks

def build_task_text_AC(child_tasks: list[dict]) -> str:
    """
    Create a readable string representation of all tasks for LLM input.
    """
    lines = []
    for t in child_tasks:
        lines.append(f"Task ID: {t['task_id']}")
        lines.append(f"Parent ID: {t['parent_id']}")
        lines.append(f"Title: {t['title']}")
        lines.append(f"Created By: {t['created_by']}")
        lines.append(f"State: {t['state']}")
        lines.append(f"Created Date: {t['created_date']}")
        lines.append(f"Description: {t['description']}")
        lines.append("=" * 50)
    return "\n".join(lines)

import requests, base64, os

ORG     = os.getenv("AZURE_ORG_URL")   # e.g. "https://dev.azure.com/yourorg"
PROJECT = os.getenv("AZURE_PROJECT")   # e.g. "G.R.A.C.E. Project"
PAT2     = os.getenv("AZURE_PAT2")       # your Personal Access Token

def auth_headers2(pat: str):
    token = base64.b64encode(f":{pat}".encode()).decode()
    return {
        "Authorization": f"Basic {token}",
        "Content-Type": "application/json-patch+json"
    }

HEADERS = auth_headers2(PAT2)

def create_task(title, description, parent_id=None, iteration_path=None):
    """
    Create a new Task work item in Azure DevOps
    """
    url = f"{ORG}/{PROJECT}/_apis/wit/workitems/$Task?api-version=7.0"

    patch_document = [
        {
            "op": "add",
            "path": "/fields/System.Title",
            "value": title,
        },
        {
            "op": "add",
            "path": "/fields/System.Description",
            "value": description,
        },
    ]

    # Add iteration if provided
    if iteration_path:
        patch_document.append({
            "op": "add",
            "path": "/fields/System.IterationPath",
            "value": iteration_path,
        })

    # Add parent link if provided
    if parent_id:
        patch_document.append({
            "op": "add",
            "path": "/relations/-",
            "value": {
                "rel": "System.LinkTypes.Hierarchy-Reverse",
                "url": f"{ORG}/_apis/wit/workitems/{parent_id}"
            },
        })

    response = requests.post(url, headers=HEADERS, json=patch_document)

    # Debugging if things go wrong
    if not response.ok:
        print("❌ Error creating task")
        print("Status:", response.status_code)
        print("Response:", response.text[:500])
        response.raise_for_status()

    return response.json()

def run_summarizer(user_stories, us, items):
    us_inputs = build_us_inputs(user_stories, us["id"])
    summary_inputs = {
        "us_id": us["id"],
        "normalized_points": "".join([tok.content for tok in us_chain.stream(us_inputs)]),
        "tasks": build_task_text(build_task_inputs(get_child_tasks(int(us["id"]), items)))
    }

    return (
        us_chain.stream(us_inputs),        # token generator
        summary_chain.stream(summary_inputs)  # token generator
    )

def run_validator(user_stories, items, us):
    # 1. Normalized bullets
    us_inputs = build_us_inputs(user_stories, us["id"])
    us_bullets = "".join([tok.content for tok in us_chain.stream(us_inputs)])

    # 2. Child tasks
    child_tasks = get_child_tasks(int(us["id"]), items)  
    formatted_tasks = build_task_inputs(child_tasks)
    tasks_text = build_task_text(formatted_tasks)

    # 3. Coverage inputs
    coverage_inputs = {
        "us_id": us["id"],
        "normalized_points": us_bullets,
        "tasks": tasks_text
    }

    return coverage_chain.stream(coverage_inputs)

def run_task_creator(user_stories, us):
    """
    Generate implementation tasks for a given User Story (US).
    Returns a list of {Task, Description} dicts.
    """
    # 1. Build inputs
    us_inputs = build_us_inputs(user_stories, us["id"])

    # 2. Run LLM → raw output
    raw_output = "".join([tok.content for tok in task_chain.stream(us_inputs)])

    # 3. Parse JSON safely
    try:
        tasks = json.loads(raw_output)
        if not isinstance(tasks, list):
            raise ValueError("LLM did not return a list of tasks")
    except Exception:
        # Fallback → wrap in list with raw text
        tasks = [{"Task": "⚠️ Parsing Failed", "Description": raw_output}]

    return tasks

def show_task_editor(us, iteration_path):
    """
    Render editable UI for tasks under a user story.

    Args:
        us (dict): User Story dict with at least {"id", "US_Title"}.
        iteration_path (str): Azure DevOps iteration path for created tasks.
    """

    # Initialize session state slot for tasks of this US
    if f"tasks_{us['id']}" not in st.session_state:
        st.session_state[f"tasks_{us['id']}"] = []

    # Ensure each task has a unique local ID
    for task in st.session_state[f"tasks_{us['id']}"]:
        if "id" not in task:
            task["id"] = str(uuid.uuid4())

    # Render UI for each task
    for task in st.session_state[f"tasks_{us['id']}"]:
        with st.container(border=True):
            title_key = f"title_{task['id']}"
            desc_key = f"desc_{task['id']}"

            new_title = st.text_input("Task Title", value=task["Task"], key=title_key)
            new_desc = st.text_area("Description", value=task["Description"], key=desc_key)

            col1, col2 = st.columns(2)
            with col1:
                if st.button("✅ Save Task", key=f"save_{task['id']}"):
                    created = create_task(
                        title=new_title,
                        description=new_desc,
                        parent_id=int(us["id"]),
                        iteration_path=iteration_path
                    )
                    st.success(f"Task created: {created['id']} - {created['fields']['System.Title']}")

            with col2:
                if st.button("❌ Reject Task", key=f"reject_{task['id']}"):
                    st.session_state[f"tasks_{us['id']}"] = [
                        t for t in st.session_state[f"tasks_{us['id']}"] if t["id"] != task["id"]
                    ]
                    st.rerun()