import streamlit as st

st.set_page_config(page_title="Agile Assistant", layout="centered")

# ------------------------------
# Main Page
# ------------------------------
st.title("📝 DevOps Assistant")
st.markdown(
    """
Welcome to the **DevOps Assistant** 👋  

This tool helps you work with **Azure DevOps User Stories and Tasks** by providing intelligent analysis and recommendations.  

It is divided into three powerful modules, accessible from the sidebar:

---

### 1. 📌 User Story Summarization
This module reviews an active **User Story** along with its associated tasks and comments.  
It generates a **simplified summary** of the User Story’s acceptance criteria, highlights current progress, and identifies **gaps** in coverage.  
Think of it as a quick snapshot of “where we are” with the story.

---

### 2. ✅ Acceptance Criteria Analysis
Here, you provide the **Acceptance Criteria** and the **child tasks** linked to the User Story.  
The assistant analyzes whether each Acceptance Criterion is **covered by tasks**, showing:  
- Which task(s) correspond to each AC.  
- Missing ACs with no task coverage.  
- Tasks that don’t map to any AC.  

This ensures nothing critical slips through the cracks.

---

### 3. 🛠️ Task Creation
Based on the **User Story and its Acceptance Criteria**, the assistant will **recommend well-structured tasks**.  
Each task suggestion includes:  
- A meaningful title.  
- A clear description aligned with the Acceptance Criteria.  

This ensures **complete coverage** of the User Story, while avoiding duplication or ambiguity.

---

👉 Use the sidebar on the left to navigate between these sections.
"""
)
