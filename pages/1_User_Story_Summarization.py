import streamlit as st
from auth import ORG, PROJECT, TEAM, PAT
from utils import (
    clean_html,
    get_iteration_id,
    get_iteration_work_item_ids,
    get_work_items,
    get_child_tasks,
    build_us_inputs,
    build_task_inputs,
    build_task_text,
    run_summarizer
)
from chains import us_chain, summary_chain



# ------------------------------
# Streamlit Page
# ------------------------------
st.header("📌 User Story Summarization")

# Sprint selection
sprint_name = st.text_input("Enter Sprint Name (e.g., Sprint 11):")

# === Fetch User Stories Button ===
if st.button("Fetch User Stories", key="fetch_us_btn"):
    try:
        iter_id, iter_obj = get_iteration_id(sprint_name if sprint_name else None)
        ids = get_iteration_work_item_ids(iter_id)
        items = get_work_items(ids)

        # Filter PBIs (User Stories)
        pbi_items = [wi for wi in items if wi["fields"].get("System.WorkItemType") == "Product Backlog Item"]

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
                "Description": f.get("System.Description", "N/A"),
                "AcceptanceCriteria": f.get("Microsoft.VSTS.Common.AcceptanceCriteria", "N/A"),
            })

        # Save results to session_state
        st.session_state["user_stories"] = user_stories
        st.session_state["items"] = items
        st.session_state["sprint_name"] = iter_obj['name']

    except Exception as e:
        st.error(f"❌ Error fetching user stories: {e}")


# ------------------------------
# Display persisted user stories
# ------------------------------
if "user_stories" in st.session_state:
    user_stories = st.session_state["user_stories"]
    items = st.session_state["items"]

    if not user_stories:
        st.warning("No user stories found for this sprint.")
    else:
        st.success(f"Found {len(user_stories)} user stories in {st.session_state['sprint_name']}")

        for us in user_stories:
            with st.expander(f"📝 {us['US_Title']} (ID: {us['id']}, State: {us['State']})"):
                st.markdown(f"**Created By:** {us['CreatedBy']}")
                st.markdown("**Description:**", unsafe_allow_html=True)
                st.markdown(us["Description"], unsafe_allow_html=True)
                st.markdown("**Acceptance Criteria:**", unsafe_allow_html=True)
                st.markdown(us["AcceptanceCriteria"], unsafe_allow_html=True)

                if st.button(f"Summarize US {us['id']}", key=f"summarize_{us['id']}"):
                    us_stream, summary_stream = run_summarizer(user_stories, us, items)

                    st.markdown("### 📊 US Brief")
                    st.write_stream((tok.content for tok in us_stream))

                    st.markdown("### 📊 Delivery Summary")
                    st.write_stream((tok.content for tok in summary_stream))



