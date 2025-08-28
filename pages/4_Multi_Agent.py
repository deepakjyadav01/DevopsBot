import json
import streamlit as st
from utils import (
    get_iteration_id,
    get_iteration_work_item_ids,
    get_work_items,run_summarizer,
    run_validator,run_task_creator,
    show_task_editor,
)
from chains import controller_chain,gap_task_chain

st.title("🤖 Multi-Agent Analysis")

sprint_name = st.text_input("Enter Sprint Name:")

iteration_path = "G.R.A.C.E. Project\\Sprint 11"
if st.button("Fetch"):
    try:
        # 1. Get iteration ID
        iter_id, iter_obj = get_iteration_id(sprint_name if sprint_name else None)

        # 2. Get work item IDs in this sprint
        ids = get_iteration_work_item_ids(iter_id)

        # 3. Fetch full work item details
        items = get_work_items(ids)

        # 4. Filter only User Stories (PBIs)
        user_stories = [
            {
                "US_Title": wi["fields"].get("System.Title", "N/A"),
                "id": str(wi["id"]),
                "State": wi["fields"].get("System.State", "N/A"),
                "CreatedBy": (
                    wi["fields"].get("System.CreatedBy", {}).get("displayName", "N/A")
                    if isinstance(wi["fields"].get("System.CreatedBy"), dict)
                    else wi["fields"].get("System.CreatedBy", "N/A")
                ),
                "Description": wi["fields"].get("System.Description", "N/A"),
                "AcceptanceCriteria": wi["fields"].get("Microsoft.VSTS.Common.AcceptanceCriteria", "N/A"),
            }
            for wi in items
            if wi["fields"].get("System.WorkItemType") == "Product Backlog Item"
        ]

        # ✅ Save in session so they persist across reruns
        st.session_state.user_stories = user_stories
        st.session_state.items = items
        st.session_state.sprint_name = iter_obj['name']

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
        st.success(f"Found {len(user_stories)} user stories in {st.session_state.sprint_name}")

        for us in user_stories:
            with st.expander(f"📝 {us['US_Title']} (ID: {us['id']}, State: {us['State']})"):
                st.markdown(f"**Created By:** {us['CreatedBy']}")
                st.markdown("**Description:**", unsafe_allow_html=True)
                st.markdown(us["Description"], unsafe_allow_html=True)
                st.markdown("**Acceptance Criteria:**", unsafe_allow_html=True)
                st.markdown(us["AcceptanceCriteria"], unsafe_allow_html=True)

                # 🔎 Analyze button
                if st.button(f"Analyze US {us['id']}", key=f"analyze_{us['id']}"):
                    # Run summarizer
                    us_bullets, summary_text = run_summarizer(user_stories, us, items)

                    # Display
                    st.markdown("### 📊 US Brief")
                    st.write_stream((tok for tok in us_bullets))

                    st.markdown("### 📊 Delivery Summary")
                    st.write_stream((tok for tok in summary_text))

                    # Orchestrator decides next step
                    controller_input = {"us_bullets": us_bullets, "summary_text": summary_text}
                    decision = "".join(tok.content for tok in controller_chain.stream(controller_input)).strip()
                    print(decision)

                    if decision == "VALIDATE":
                        st.info("🔍 Controller chose **Validation**")

                        # 1. Run validator → coverage stream
                        coverage_stream = run_validator(user_stories, items, us)

                        # Collect coverage text
                        coverage_text = "".join([tok.content for tok in coverage_stream])

                        # Show coverage
                        st.markdown("### 📊 Acceptance Criteria Coverage")
                        st.markdown(coverage_text)

                        # 2. Feed into gap_task_chain
                        gap_inputs = {"coverage_text": coverage_text}
                        st.info("🔍 Controller chose **Task Creation**")
                        task_output = "".join([tok.content for tok in gap_task_chain.stream(gap_inputs)]).strip()

                        if task_output.upper().startswith("NO TASKS NEEDED"):
                            st.success("✅ No new tasks are needed for this user story.")
                        else:
                            try:
                                tasks = json.loads(task_output)
                                st.session_state[f"tasks_{us['id']}"] = tasks
                            except Exception as e:
                                st.error(f"⚠️ Could not parse tasks JSON: {e}")
                                st.text(task_output)

                    elif decision == "CREATE_TASKS":
                        st.info("📝 Controller chose **Task Creation**")
                        tasks = run_task_creator(us)
                        st.session_state[f"tasks_{us['id']}"] = tasks

                    else:
                        st.info("✅ Controller decided no further action is needed.")

                # 🔄 Always show task editor if tasks exist in session
                if f"tasks_{us['id']}" in st.session_state and st.session_state[f"tasks_{us['id']}"]:
                    st.markdown("### 📝 Suggested New Tasks")
                    show_task_editor(us, iteration_path=iteration_path)
