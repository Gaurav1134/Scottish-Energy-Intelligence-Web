import streamlit as st
import pandas as pd
import requests

from utils.property_lookup import (
    lookup_properties,
    get_address,
    get_property_details,
    normalise_postcode
)


def render_property_search():

    st.header("Property Energy Search")

    st.write(
        "Find available energy performance information for a "
        "Scottish residential property."
    )

    # allowing users to search without triggering repeated API requests
    with st.form("property_search_form", clear_on_submit=True):

        postcode = st.text_input(
            "Enter your postcode",
            placeholder="e.g. G12 8QQ"
        )

        consent = st.checkbox(
            "I understand that my postcode will be sent "
            "to the Scottish EPC Data API."
        )

        submitted = st.form_submit_button(
            "Search properties",
            type="primary"
        )

    # clearing previous results when a new search begins
    if submitted:

        st.session_state.pop("epc_search_results", None)
        st.session_state.pop("epc_property_choice", None)
        st.session_state.pop("selected_epc_property", None)

        if not postcode.strip():

            st.warning("Please enter a postcode.")

        elif not consent:

            st.warning("Please confirm the postcode lookup permission.")

        else:

            try:

                postcode = normalise_postcode(postcode)

                with st.spinner("Searching Scottish EPC records..."):

                    properties, complete = lookup_properties(postcode)

                # keeping results available when Streamlit reruns
                st.session_state["epc_search_results"] = {
                    "postcode": postcode,
                    "properties": properties,
                    "complete": complete
                }

            except requests.exceptions.RequestException:

                st.error("Unable to connect to the EPC database.")

            except ValueError:

                st.error("Invalid postcode or unexpected API response.")

            except RuntimeError as error:

                st.error(str(error))

            except (OSError, KeyError):

                st.error("The API credentials could not be loaded.")

    # allowing users to remove their property search results
    if st.button("Clear results", key="clear_epc_results"):

        st.session_state.pop("epc_search_results", None)
        st.session_state.pop("epc_property_choice", None)
        st.session_state.pop("selected_epc_property", None)

        return

    # retrieving search results from the current session
    results = st.session_state.get("epc_search_results")

    if results is None:
        return

    properties = results["properties"]

    st.subheader(f"Search results for {results['postcode']}")

    if not results["complete"]:

        st.warning("Additional property records may be available.")

    if not properties:

        st.info("No matching properties were found in the returned records.")

        return

    st.success(f"{len(properties)} property records found.")

    # allowing the user to confirm the correct property
    selected = st.selectbox(
        "Select your property",
        options=list(range(len(properties))),
        format_func=lambda index: get_address(properties[index]),
        index=None,
        placeholder="Choose your property",
        key="epc_property_choice"
    )

    if selected is None:

        st.session_state.pop("selected_epc_property", None)

        return

    # retrieving energy information for the selected property
    record = properties[selected]

    details = get_property_details(record)

    # keeping selected property information ready for chatbot integration
    st.session_state["selected_epc_property"] = details

    st.divider()

    st.subheader("Property energy profile")

    st.text(str(details["Property address"]))

    # displaying the main energy performance indicators
    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Current EPC rating",
        str(details["Current EPC rating"])
    )

    col2.metric(
        "Potential EPC rating",
        str(details["Potential EPC rating"])
    )

    col3.metric(
        "Floor area (m²)",
        str(details["Floor area (m²)"])
    )

    # displaying current and potential energy efficiency scores
    col4, col5 = st.columns(2)

    col4.metric(
        "Current efficiency score",
        str(details["Current efficiency score"])
    )

    col5.metric(
        "Potential efficiency score",
        str(details["Potential efficiency score"])
    )

    st.divider()

    st.subheader("Property assessment details")

    # organising the available property information into a readable table
    details_table = pd.DataFrame(
        [
            {"Information": name, "Recorded value": str(value)}
            for name, value in details.items()
        ]
    )

    st.dataframe(
        details_table,
        hide_index=True,
        use_container_width=True
    )

    # explaining that the information is based on recorded assessments
    st.info(
        "This information comes from a recorded EPC assessment. "
        "It may not reflect recent property improvements or "
        "actual household energy consumption."
    )

    st.caption(
        "Source: Scottish EPC Data API, using Scottish Government data."
    )

    st.markdown(
        "[View the official Scottish EPC Register]"
        "(https://www.scottishepcregister.org.uk/)"
    )