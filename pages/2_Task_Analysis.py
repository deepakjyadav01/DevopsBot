import streamlit as st
from utils import (
    clean_html,
    get_iteration_id,
    get_iteration_work_item_ids,
    get_work_items,
    get_child_tasks,
    build_us_inputs,
    build_task_inputs,
    build_task_text,run_validator
)
from chains import coverage_chain, us_chain


# ------------------------------
# Streamlit Page
# ------------------------------
st.title("✅ Acceptance Criteria vs Tasks Analysis")

# ------------------------------
# Session State Setup
# ------------------------------
if "user_stories" not in st.session_state:
    st.session_state.user_stories = []
if "work_items" not in st.session_state:  # ✅ use consistent key name
    st.session_state.work_items = []
if "coverage_results" not in st.session_state:
    st.session_state.coverage_results = {}

# ------------------------------
# Sprint selection
# ------------------------------
sprint_name = st.text_input("Enter Sprint Name (e.g., Sprint 11):")

if st.button("Fetch User Stories", key="fetch_us_btn_ac"):
    try:
        # Get iteration + items
        iter_id, iter_obj = get_iteration_id(sprint_name if sprint_name else None)
        ids = get_iteration_work_item_ids(iter_id)
        items = get_work_items(ids)

        # Filter for PBIs
        pbi_items = [
            wi
            for wi in items
            if wi["fields"].get("System.WorkItemType") == "Product Backlog Item"
        ]

        user_stories = []
        for pbi in pbi_items:
            f = pbi["fields"]
            user_stories.append(
                {
                    "US_Title": f.get("System.Title", "N/A"),
                    "id": str(pbi["id"]),
                    "State": f.get("System.State", "N/A"),
                    "CreatedBy": (
                        f.get("System.CreatedBy", {}).get("displayName", "N/A")
                        if isinstance(f.get("System.CreatedBy"), dict)
                        else f.get("System.CreatedBy", "N/A")
                    ),
                    "Description": f.get("System.Description", "N/A"),
                    "AcceptanceCriteria": f.get(
                        "Microsoft.VSTS.Common.AcceptanceCriteria", "N/A"
                    ),
                }
            )

        # Save in session
        st.session_state.user_stories = user_stories
        st.session_state.work_items = items  # ✅ now stored as work_items

        if not user_stories:
            st.warning("No user stories found for this sprint.")
        else:
            st.success(f"Found {len(user_stories)} user stories in {iter_obj['name']}")

    except Exception as e:
        st.error(f"❌ Error fetching user stories: {e}")


# ------------------------------
# Show User Stories (from session)
# ------------------------------
for us in st.session_state.user_stories:
    with st.expander(f"📝 {us['US_Title']} (ID: {us['id']}, State: {us['State']})"):
        st.markdown(f"**Created By:** {us['CreatedBy']}")
        st.markdown("**Description:**", unsafe_allow_html=True)
        st.markdown(us["Description"], unsafe_allow_html=True)
        st.markdown("**Acceptance Criteria:**", unsafe_allow_html=True)
        st.markdown(us["AcceptanceCriteria"], unsafe_allow_html=True)

        # --- Validation button ---
        if st.button(f"Validate Tasks for US {us['id']}", key=f"validate_{us['id']}"):
            st.session_state.coverage_results[us["id"]] = True
        # --- Display results if already validated ---

        if us["id"] in st.session_state.coverage_results:
            st.markdown("### 📊 Acceptance Criteria Coverage")
            st.write_stream(
                (
                    tok.content
                    for tok in run_validator(
                        st.session_state.user_stories,
                        st.session_state.work_items,
                        us
                    )
                )
            )
