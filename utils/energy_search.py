import streamlit as st
import pandas as pd
import re


def render_energy_search(data_path, summary):

    # Creating the search interface
    st.subheader("Explore Scottish Home Energy")

    with st.form("energy_search"):

        question = st.text_input(
            "Search the data or ask an energy question",
            placeholder="e.g. How can I improve my EPC rating?"
        )

        submitted = st.form_submit_button(
            "Search",
            type="primary"
        )

    st.caption(
        "Try: EPC D, flats, carbon emissions, "
        "energy savings or home insulation."
    )

    # Retaining the search when the page refreshes
    if submitted:
        st.session_state["energy_question"] = question.strip()

    question = st.session_state.get("energy_question", "")

    if not question:
        return

    # Loading the aggregated analytical datasets
    ratings = pd.read_csv(data_path / "epc_distribution.csv")
    properties = pd.read_csv(data_path / "property_summary.csv")
    energy = pd.read_csv(data_path / "energy_by_rating.csv")

    query = question.lower().replace("–", "-")
    words = set(re.findall(r"\b\w+\b", query))

    answered = False

    st.markdown("### Search results")

    # Identifying a specific EPC rating in the question
    rating_match = re.search(
        r"\b(?:epc(?:\s+band|\s+rating)?|band|rating)\s+([a-g])\b",
        query
    )

    if rating_match:

        grade = rating_match.group(1).upper()

        result = ratings[ratings["EPC_Rating"] == grade]

        if not result.empty:

            count = int(result["Assessments"].iloc[0])

            st.write(
                f"The Q3 2025 dataset contains "
                f"{count:,} assessments rated EPC {grade}."
            )

            if grade in ["A", "B", "C"]:
                st.write(
                    "This rating belongs to the A–C group "
                    "used in our research."
                )
            else:
                st.write(
                    "This rating falls below band C and "
                    "may indicate opportunities for improvement."
                )

            # Displaying additional energy statistics
            details = energy[
                energy["CURRENT_ENERGY_RATING"] == grade
            ]

            if not details.empty:
                st.dataframe(details, hide_index=True)

            answered = True

    # Searching the available property types
    property_matches = properties[
        properties["PROPERTY_TYPE"].astype(str).apply(
            lambda value: bool(
                re.search(
                    rf"\b{re.escape(value.lower())}s?\b",
                    query
                )
            )
        )
    ]

    if not property_matches.empty:

        st.markdown("#### Property type results")

        st.dataframe(
            property_matches,
            hide_index=True
        )

        answered = True

    # Displaying the overall efficiency results
    if words.intersection(
        {"inefficient", "inefficiency", "distribution", "statistics"}
    ):

        st.write(
            f"{summary['inefficient_percentage']}% of "
            "the analysed EPC assessments are rated D–G."
        )

        st.dataframe(ratings, hide_index=True)

        answered = True

    # Searching the energy and emissions statistics
    if words.intersection(
        {"carbon", "emissions", "consumption", "savings", "potential"}
    ):

        st.markdown("#### Energy performance statistics")

        st.dataframe(energy, hide_index=True)

        st.caption(
            "Potential savings are modelled three-year estimates, "
            "not guaranteed household savings."
        )

        answered = True

    # Explaining EPC ratings in simple language
    if "what is epc" in query or "meaning of epc" in query:

        st.write(
            "An Energy Performance Certificate measures "
            "the estimated energy efficiency of a property. "
            "A is the highest rating band and G is the lowest."
        )

        answered = True

    # Providing general energy improvement guidance
    if words.intersection(
        {
            "improve", "insulation", "cold", "heating",
            "bills", "bill", "retrofit", "solution",
            "draught", "damp"
        }
    ):

        st.markdown("#### Possible next steps")

        st.write(
            "High energy consumption or poor energy efficiency "
            "may be associated with several property characteristics. "
            "Individual circumstances need to be assessed."
        )

        st.markdown("""
        - Review the recommendations on your property's EPC.
        - Investigate suitable loft and wall insulation options.
        - Check heating controls and heating system efficiency.
        - Consider draught-proofing while maintaining ventilation.
        - Seek qualified advice before making major improvements.
        """)

        st.markdown(
            "[Get personalised guidance from Home Energy Scotland]"
            "(https://www.homeenergyscotland.org/home-energy-check)"
        )

        answered = True

    # Allowing users to explore all available summary data
    if "all data" in query or "dataset" in words:

        st.markdown("#### EPC ratings")
        st.dataframe(ratings, hide_index=True)

        st.markdown("#### Property characteristics")
        st.dataframe(properties, hide_index=True)

        st.markdown("#### Energy statistics")
        st.dataframe(energy, hide_index=True)

        answered = True

    # Handling questions outside the available data
    if not answered:

        st.info(
            "We do not have enough information to answer "
            "this question. Try an EPC rating, property type, "
            "energy consumption or home improvement question."
        )

    st.caption(
        "Analytical source: Scottish Government domestic "
        "EPC assessments, Q3 2025."
    )