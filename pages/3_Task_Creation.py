import json
import streamlit as st
from utils import (
    clean_html,
    get_iteration_id,
    get_iteration_work_item_ids,
    get_work_items,
    build_us_inputs,
    create_task,
    run_task_creator,
    show_task_editor
)

from chains import task_chain

iteration_path = "G.R.A.C.E. Project\\Sprint 11"
st.title("🛠️ Task Creation")

# ------------------------------
# Session State Setup
# ------------------------------
if "user_stories" not in st.session_state:
    st.session_state.user_stories = []
if "items" not in st.session_state:
    st.session_state.items = []
if "task_suggestions" not in st.session_state:
    st.session_state.task_suggestions = {}

# ------------------------------
# Automatically fetch *latest sprint*
# ------------------------------
try:
    # Pass None → get_iteration_id will fetch latest/active sprint
    iter_id, iter_obj = get_iteration_id(None)
    ids = get_iteration_work_item_ids(iter_id)
    items = get_work_items(ids)

    # Filter PBIs
    pbi_items = [
        wi for wi in items
        if wi["fields"].get("System.WorkItemType") == "Product Backlog Item"
    ]

    user_stories = []
    for pbi in pbi_items:
        f = pbi["fields"]
        user_stories.append({
            "US_Title": f.get("System.Title", "N/A"),
            "id": str(pbi["id"]),
            "State": f.get("System.State", "N/A"),
            "CreatedBy": (
                f.get("System.CreatedBy", {}).get("displayName", "N/A")
                if isinstance(f.get("System.CreatedBy"), dict)
                else f.get("System.CreatedBy", "N/A")
            ),
            "Description": clean_html(f.get("System.Description", "N/A")),
            "AcceptanceCriteria": clean_html(f.get("Microsoft.VSTS.Common.AcceptanceCriteria", "N/A")),
        })

    # Save in session
    st.session_state.user_stories = user_stories
    st.session_state.items = items

    if not user_stories:
        st.warning(f"No user stories found for {iter_obj['name']}")
    else:
        st.success(f"📌 Loaded {len(user_stories)} user stories from latest sprint: {iter_obj['name']}")

except Exception as e:
    st.error(f"❌ Error fetching latest sprint: {e}")


# ------------------------------
# Display user stories & task generation
# ------------------------------
for us in st.session_state.user_stories:
    with st.expander(f"📝 {us['US_Title']} (ID: {us['id']}, State: {us['State']})"):
        st.markdown(f"**Created By:** {us['CreatedBy']}")
        st.markdown("**Description:**", unsafe_allow_html=True)
        st.markdown(us["Description"], unsafe_allow_html=True)
        st.markdown("**Acceptance Criteria:**", unsafe_allow_html=True)
        st.markdown(us["AcceptanceCriteria"], unsafe_allow_html=True)

        if st.button(f"Generate Tasks for US {us['id']}", key=f"gen_tasks_{us['id']}"):
            tasks = run_task_creator(st.session_state.user_stories, us)
            st.session_state[f"tasks_{us['id']}"] = tasks

        # 🔄 Reusable editor UI (pass iteration path explicitly)
        show_task_editor(us, iteration_path=iteration_path)