import streamlit as st
import pandas as pd
import joblib
import warnings
from pathlib import Path
from sklearn.exceptions import InconsistentVersionWarning
from sklearn.linear_model import LogisticRegression


# Loading and checking the original trained model
def load_model(model_path):

    with warnings.catch_warnings():

        warnings.simplefilter(
            "error",
            InconsistentVersionWarning
        )

        model = joblib.load(model_path)

    # Checking that the correct classifier was loaded
    if not isinstance(
        model.named_steps["model"],
        LogisticRegression
    ):
        raise ValueError("Unexpected prediction model.")

    # Checking the original training features
    expected_features = {
        "PROPERTY_TYPE",
        "TOTAL_FLOOR_AREA",
        "WALL_DESCRIPTION"
    }

    if set(model.feature_names_in_) != expected_features:
        raise ValueError("Model features do not match.")

    # Checking the binary classification labels
    if set(model.classes_) != {0, 1}:
        raise ValueError("Unexpected model classes.")

    return model


# Retrieving the actual categories learned during training
def get_model_categories(model):

    preprocessing = model.named_steps["preprocessing"]

    categorical = preprocessing.named_transformers_["categorical"]

    encoder = categorical.named_steps["encoder"]

    property_types = [
        value for value in encoder.categories_[0]
        if pd.notna(value)
    ]

    wall_descriptions = [
        value for value in encoder.categories_[1]
        if pd.notna(value)
    ]

    return property_types, wall_descriptions


# Arranging the input variables in the original training order
def prepare_input(model, property_type, floor_area, wall_description):

    input_data = pd.DataFrame({
        "PROPERTY_TYPE": [property_type],
        "TOTAL_FLOOR_AREA": [floor_area],
        "WALL_DESCRIPTION": [wall_description]
    })

    return input_data[list(model.feature_names_in_)]


# Creating the interactive property prediction tool
def render_energy_prediction(model_path):

    st.header("Energy Efficiency Prediction")

    st.write(
        "Enter your property's characteristics to obtain "
        "an estimated energy efficiency classification."
    )

    st.caption(
        "No property address or personal information is required."
    )

    # Checking that the original model is available
    if not model_path.exists():

        st.error("The trained prediction model is missing.")

        return

    # Loading the real model and its trained categories
    try:

        model = load_model(model_path)

        property_types, wall_descriptions = (
            get_model_categories(model)
        )

    except InconsistentVersionWarning as error:

        st.error(
            f"Model compatibility issue. Training version: "
            f"{error.original_sklearn_version}. "
            f"Current version: {error.current_sklearn_version}."
        )

        return

    except Exception as error:

        st.error(
            f"Unable to initialise the prediction model: "
            f"{type(error).__name__}"
        )

        return

    # Collecting the property characteristics
    with st.form("property_prediction"):

        property_type = st.selectbox(
            "Property type",
            property_types,
            index=None,
            placeholder="Select your property type"
        )

        floor_area = st.number_input(
            "Total floor area (m²)",
            min_value=15.0,
            max_value=1327.0,
            value=None,
            step=1.0,
            placeholder="Example: 85"
        )

        wall_description = st.selectbox(
            "Wall construction and insulation",
            wall_descriptions,
            index=None,
            placeholder="Select the wall description"
        )

        st.caption(
            "Use the wall description recorded on your EPC "
            "where possible. Do not guess if you are unsure."
        )

        submitted = st.form_submit_button(
            "Predict Energy Efficiency",
            type="primary"
        )

    # Processing the information after submission
    if submitted:

        if (
            property_type is None
            or floor_area is None
            or wall_description is None
        ):

            st.warning("Please complete all three fields.")

            return

        # Preparing the information for the trained pipeline
        input_data = prepare_input(
            model,
            property_type,
            floor_area,
            wall_description
        )

        # Generating the prediction using the original model
        prediction = int(model.predict(input_data)[0])

        probabilities = model.predict_proba(input_data)[0]

        # Locating the score for the D–G classification
        inefficient_index = list(model.classes_).index(1)

        inefficient_score = probabilities[inefficient_index]

        st.divider()

        st.subheader("Prediction Result")

        # Displaying the estimated energy efficiency group
        if prediction == 1:

            st.warning(
                "Estimated energy efficiency group: EPC D–G"
            )

            st.write(
                "An individual energy assessment may help "
                "identify suitable improvement opportunities."
            )

        else:

            st.success(
                "Estimated energy efficiency group: EPC A–C"
            )

            st.write(
                "The submitted characteristics are associated "
                "with the higher-efficiency group in the model."
            )

        # Presenting the model score without overstating certainty
        st.metric(
            "Model score for EPC D–G",
            f"{inefficient_score:.1%}"
        )

        st.caption(
            "This score is generated by a class-weighted model "
            "and is not a calibrated individual risk probability."
        )

        # Displaying the submitted property characteristics
        with st.expander("View Submitted Property Details"):

            st.dataframe(
                input_data,
                hide_index=True
            )

        st.markdown(
            "[Explore personalised energy advice]"
            "(https://www.homeenergyscotland.org/home-energy-check)"
        )

    # Explaining the intended use of the prediction tool
    st.info(
        "This tool provides an exploratory estimate using "
        "three property characteristics. It cannot issue "
        "or replace an official EPC assessment."
    )


# Testing the saved model independently of the website
if __name__ == "__main__":

    root = Path(__file__).resolve().parents[1]

    model = load_model(
        root / "models" / "best_energy_model.pkl"
    )

    property_types, wall_descriptions = (
        get_model_categories(model)
    )

    print("Model loaded successfully.")
    print("Classifier:", type(model.named_steps["model"]).__name__)
    print("Training features:", list(model.feature_names_in_))
    print("Model classes:", list(model.classes_))
    print("Available property types:", len(property_types))
    print("Available wall descriptions:", len(wall_descriptions))

    # Testing inference using recognised categories
    test_input = prepare_input(
        model,
        property_types[0],
        78.0,
        wall_descriptions[0]
    )

    print("Test prediction:", model.predict(test_input))
    print("Model scores:", model.predict_proba(test_input))
    print("Prediction pipeline test completed successfully.")