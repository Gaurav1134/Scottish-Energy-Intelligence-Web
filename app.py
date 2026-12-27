import streamlit as st
import pandas as pd
import plotly.express as px
import json
from pathlib import Path
from utils.energy_search import render_energy_search
from utils.property_page import render_property_search
from utils.property_assistant import render_property_assistant
from utils.ai_assistant import render_ai_assistant

# Configuring the main website
st.set_page_config(
    page_title="Scottish Energy Intelligence",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Locating the project folders
root = Path(__file__).resolve().parent
data_path = root / "data"
outputs = root / "outputs"

# Loading the original dashboard indicators
with open(data_path / "overview.json", encoding="utf-8") as file:
    summary = json.load(file)

# Loading the exported analytical results
ratings = pd.read_csv(data_path / "epc_distribution.csv")
properties = pd.read_csv(data_path / "property_summary.csv")
energy = pd.read_csv(data_path / "energy_by_rating.csv")

# Loading the machine learning results
comparison = pd.read_csv(
    outputs / "metrics/model_comparison.csv",
    index_col=0
).rename_axis("Model").reset_index()

test_results = pd.read_csv(
    outputs / "metrics/final_test_results.csv"
)

scores = test_results.set_index("Metric")["Score"]

# Loading the housing cluster profiles
clusters = pd.read_csv(
    outputs / "tables/housing_cluster_summary.csv",
    index_col=0
).rename_axis("Cluster").reset_index()

clusters["Cluster"] = clusters["Cluster"].astype(int)

# Recording the membership counts from Notebook 07
cluster_counts = {
    0: 2145,
    1: 23311,
    2: 5858,
    3: 15028
}

clusters["Assessments"] = clusters["Cluster"].map(cluster_counts)

# Finding the cluster with the lowest median EPC score
priority = clusters.loc[
    clusters["CURRENT_ENERGY_EFFICIENCY"].idxmin()
]

# Defining the main chart colours
BLUE = "#386A92"
GREY = "#A7B7C3"
AMBER = "#B58B42"

# Creating a reusable chart display function
def display_chart(fig):

    fig.update_layout(
        template="plotly_white",
        height=400,
        margin=dict(l=10, r=10, t=30, b=10)
    )

    st.plotly_chart(fig, theme=None)


# Creating a function for displaying the original research figures
def display_figure(filename):

    path = outputs / "figures" / filename

    if path.exists():
        st.image(str(path))
    else:
        st.warning(f"Figure unavailable: {filename}")


# Displaying the website heading
st.title("Scottish Energy Intelligence")

st.caption(
    "Residential energy analytics · University of the West of Scotland"
)

# Creating the separate dashboard sections
(
    overview,
    modelling,
    segmentation,
    retrofit,
    explorer,
    property_search,
    search
) = st.tabs([
    "Overview",
    "Model Evaluation",
    "Housing Segmentation",
    "Retrofit Analysis",
    "Data Explorer",
    "Property Search",
    "Search & Guidance"
])


# OVERVIEW PAGE

with overview:

    st.header("Residential Energy Performance")

    st.caption(
        f"Analysis period: {summary['analysis_period']}"
    )

    # Displaying the four main indicators
    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "EPC Assessments",
        f"{summary['total_assessments']:,}"
    )

    c2.metric(
        "EPC A–C",
        f"{summary['efficient_percentage']}%"
    )

    c3.metric(
        "EPC D–G",
        f"{summary['inefficient_percentage']}%"
    )

    c4.metric(
        "Mean EPC Score",
        f"{summary['mean_current_epc']:.2f}"
    )

    st.divider()

    left, right = st.columns([2, 1])

    with left:

        st.subheader("EPC Rating Distribution")

        # Allowing users to switch between chart views
        view = st.radio(
            "Display",
            ["Individual EPC ratings", "Efficiency groups"],
            horizontal=True
        )

        if view == "Individual EPC ratings":

            chart_data = ratings.copy()

            chart_data["Group"] = chart_data["EPC_Rating"].apply(
                lambda rating:
                "A–C" if rating in ["A", "B", "C"] else "D–G"
            )

            x_column = "EPC_Rating"

        else:

            chart_data = pd.DataFrame({
                "Group": ["A–C", "D–G"],
                "Assessments": [
                    summary["efficient_assessments"],
                    summary["inefficient_assessments"]
                ]
            })

            x_column = "Group"

        # Creating the interactive EPC distribution chart
        fig = px.bar(
            chart_data,
            x=x_column,
            y="Assessments",
            color="Group",
            text="Assessments",
            color_discrete_map={
                "A–C": BLUE,
                "D–G": AMBER
            },
            labels={x_column: "EPC Rating"}
        )

        fig.update_traces(
            texttemplate="%{y:,}",
            textposition="outside",
            cliponaxis=False
        )

        fig.update_yaxes(
            range=[0, chart_data["Assessments"].max() * 1.2]
        )

        display_chart(fig)

    with right:

        st.subheader("Dataset Summary")

        dataset_info = pd.DataFrame({
            "Description": [
                "Quarterly files available",
                "Inventory period",
                "Analysis period",
                "Original variables",
                "Cleaned assessments"
            ],
            "Value": [
                "40",
                "2016–2026",
                summary["analysis_period"],
                "106",
                f"{summary['total_assessments']:,}"
            ]
        })

        st.dataframe(dataset_info, hide_index=True)

        st.info(
            "The main analysis uses Q3 2025. "
            "Historical files were inventoried separately."
        )

        st.caption(
            "EPC assessments are not necessarily unique properties."
        )


# MODEL EVALUATION PAGE

with modelling:

    st.header("Model Evaluation")

    st.caption(
        "Logistic Regression selected using grouped "
        "cross-validation F1-score."
    )

    # Displaying the actual held-out model performance
    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Test Accuracy", f"{scores['Accuracy']:.2%}")
    c2.metric("ROC-AUC", f"{scores['ROC AUC']:.4f}")
    c3.metric("F1-Score", f"{scores['F1 Score']:.4f}")
    c4.metric("Recall", f"{scores['Recall']:.2%}")

    st.divider()

    left, right = st.columns([2, 1])

    with left:

        st.subheader("Model Comparison")

        # Allowing users to compare different evaluation metrics
        metric_options = {
            "F1-Score": "f1",
            "Accuracy": "accuracy",
            "Balanced Accuracy": "balanced_accuracy",
            "Precision": "precision",
            "Recall": "recall",
            "ROC-AUC": "roc_auc"
        }

        selected_metric = st.selectbox(
            "Evaluation metric",
            list(metric_options.keys())
        )

        metric_column = metric_options[selected_metric]

        # Sorting models by the selected performance measure
        model_data = comparison.sort_values(
            metric_column,
            ascending=False
        )

        fig = px.bar(
            model_data,
            x=metric_column,
            y="Model",
            orientation="h",
            text=metric_column,
            labels={metric_column: selected_metric},
            color_discrete_sequence=[BLUE]
        )

        fig.update_traces(
            texttemplate="%{x:.4f}",
            textposition="outside",
            cliponaxis=False
        )

        fig.update_xaxes(range=[0, 1.1])
        fig.update_yaxes(autorange="reversed")

        display_chart(fig)

    with right:

        st.subheader("Held-out Confusion Matrix")

        # Using the recorded confusion matrix from Notebook 06
        confusion = pd.DataFrame(
            [[4810, 1363], [879, 2217]],
            index=["Actual A–C", "Actual D–G"],
            columns=["Predicted A–C", "Predicted D–G"]
        )

        st.table(confusion)

        train, test = st.columns(2)

        train.metric("Training", "37,073")
        test.metric("Test", "9,269")

        st.caption(
            "No shared building references between "
            "training and test partitions."
        )

    # Providing plain-language explanations of the model metrics
    with st.expander("What do these results mean?"):

        st.markdown("""
        - **Accuracy:** The percentage of correct classifications.
        - **Recall:** How many D–G assessments were correctly identified.
        - **Precision:** How many predicted D–G assessments were actually D–G.
        - **F1-score:** A balance between precision and recall.
        - **ROC-AUC:** The ability to distinguish between the two groups.

        The model supports preliminary screening. It does not issue
        an official Energy Performance Certificate.
        """)

    # Displaying additional evaluation evidence
    chart1, chart2 = st.columns(2)

    with chart1:
        st.subheader("ROC Curve")
        display_figure("15_roc_curve.png")

    with chart2:
        st.subheader("Precision-Recall Curve")
        display_figure("16_precision_recall.png")

    st.subheader("Feature Importance")
    display_figure("17_feature_importance.png")

    with st.expander("Complete Model Evaluation Results"):
        st.dataframe(test_results, hide_index=True)


# HOUSING SEGMENTATION PAGE

with segmentation:

    st.header("Housing Segmentation")

    st.caption(
        "K-Means clustering using four standardised numerical features."
    )

    # Displaying the recorded clustering evaluation
    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Housing Clusters", len(clusters))
    c2.metric("Clustered Assessments", f"{clusters['Assessments'].sum():,}")
    c3.metric("Silhouette Score", "0.3719")
    c4.metric("PCA Variance", "88.72%")

    st.divider()

    left, right = st.columns([2, 1])

    with left:

        st.subheader("Distribution of Housing Clusters")

        plot_clusters = clusters.copy()

        plot_clusters["Cluster Name"] = (
            "Cluster " + plot_clusters["Cluster"].astype(str)
        )

        fig = px.bar(
            plot_clusters,
            x="Assessments",
            y="Cluster Name",
            orientation="h",
            text="Assessments",
            color_discrete_sequence=[BLUE]
        )

        fig.update_traces(
            texttemplate="%{x:,}",
            textposition="outside"
        )

        fig.update_yaxes(autorange="reversed")

        fig.update_xaxes(
            range=[
                0,
                plot_clusters["Assessments"].max() * 1.25
            ]
        )

        display_chart(fig)

    with right:

        st.subheader("Cluster Profiles")

        profile = clusters[[
            "Cluster",
            "Assessments",
            "CURRENT_ENERGY_EFFICIENCY"
        ]].rename(columns={
            "CURRENT_ENERGY_EFFICIENCY": "Median EPC"
        })

        st.dataframe(profile, hide_index=True)

        st.info(
            f"Cluster {int(priority['Cluster'])} has "
            f"the lowest median EPC score of "
            f"{priority['CURRENT_ENERGY_EFFICIENCY']:.0f}."
        )

        st.caption(
            "Clusters are exploratory groups, not official "
            "housing classifications."
        )

    st.subheader("Housing Cluster Visualisation")
    display_figure("18_housing_clusters.png")

    st.subheader("Cluster Characteristics")
    display_figure("20_cluster_heatmap.png")

    with st.expander("Complete Cluster Statistics"):
        st.dataframe(clusters, hide_index=True)


# RETROFIT ANALYSIS PAGE

with retrofit:

    st.header("Retrofit Analysis")

    st.caption(
        "Exploring potential improvements in residential energy efficiency."
    )

    # Displaying the main retrofit indicators
    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Below EPC Band C",
        f"{summary['inefficient_assessments']:,}"
    )

    c2.metric(
        "Current Mean EPC",
        f"{summary['mean_current_epc']:.2f}"
    )

    c3.metric(
        "Potential Mean EPC",
        f"{summary['mean_potential_epc']:.2f}"
    )

    c4.metric(
        "Lowest Cluster Median",
        f"{priority['CURRENT_ENERGY_EFFICIENCY']:.0f}"
    )

    st.divider()

    left, right = st.columns([2, 1])

    with left:

        st.subheader("Current vs Potential Energy Efficiency")

        retrofit_data = pd.DataFrame({
            "Assessment": ["Current", "Modelled Potential"],
            "Mean EPC Score": [
                summary["mean_current_epc"],
                summary["mean_potential_epc"]
            ]
        })

        fig = px.bar(
            retrofit_data,
            x="Assessment",
            y="Mean EPC Score",
            text="Mean EPC Score",
            color="Assessment",
            color_discrete_map={
                "Current": GREY,
                "Modelled Potential": BLUE
            }
        )

        fig.update_traces(textposition="outside")
        fig.update_layout(showlegend=False)

        display_chart(fig)

    with right:

        st.subheader("Priority for Further Review")

        st.metric(
            "Housing Cluster",
            int(priority["Cluster"])
        )

        st.metric(
            "Assessments",
            f"{int(priority['Assessments']):,}"
        )

        st.write(
            "This cluster has the lowest median EPC score "
            "and may warrant further retrofit assessment."
        )

        st.warning(
            "Potential EPC improvements are modelled estimates, "
            "not guaranteed outcomes."
        )

    st.subheader("Estimated Energy Savings by EPC Band")

    savings_chart = px.bar(
        energy,
        x="CURRENT_ENERGY_RATING",
        y="Median_Potential_Savings",
        labels={
            "CURRENT_ENERGY_RATING": "EPC Rating",
            "Median_Potential_Savings": "Median 3-Year Savings (£)"
        },
        color_discrete_sequence=[BLUE]
    )

    display_chart(savings_chart)

    st.caption(
        "These are modelled three-year energy savings estimates. "
        "Actual household savings will vary."
    )

    st.markdown(
        "[Explore professional energy improvement guidance]"
        "(https://www.homeenergyscotland.org/home-energy-check)"
    )


# INTERACTIVE DATA EXPLORER PAGE

with explorer:

    st.header("Interactive Data Explorer")

    datasets = {
        "EPC Rating Distribution": ratings,
        "Property Type Analysis": properties,
        "Energy and Emissions": energy
    }

    # Selecting the required analytical dataset
    selection = st.selectbox(
        "Choose a dataset",
        list(datasets.keys())
    )

    filtered = datasets[selection].copy()

    category = filtered.columns[0]

    # Allowing users to filter the selected dataset
    selected = st.multiselect(
        "Filter categories",
        filtered[category].dropna().unique().tolist()
    )

    if selected:
        filtered = filtered[
            filtered[category].isin(selected)
        ]

    st.dataframe(filtered, hide_index=True)

    # Identifying the measurements available for visualisation
    measures = (
        filtered.select_dtypes(include="number")
        .columns.tolist()
    )

    if measures and not filtered.empty:

        measure = st.selectbox(
            "Select chart measurement",
            measures
        )

        fig = px.bar(
            filtered,
            x=category,
            y=measure,
            color_discrete_sequence=[BLUE]
        )

        display_chart(fig)

    # Allowing users to download the selected aggregate statistics
    st.download_button(
        "Download Filtered Data",
        filtered.to_csv(index=False),
        file_name="scottish_energy_data.csv",
        mime="text/csv"
    )

    st.caption(
        "This data explorer provides only aggregated analytical statistics. "
        "The separate Property Search section retrieves available EPC records "
        "from an external data source."
    )


# PROPERTY SEARCH PAGE

with property_search:

    st.caption(
        "This lookup uses the Scottish EPC Data API, separately from "
        f"the {summary['analysis_period']} research dataset."
    )

    render_property_search()


# SEARCH AND ENERGY GUIDANCE PAGE

with search:

    st.header("Energy Search and Guidance")

    st.write(
        "Ask questions about Scottish housing energy efficiency, "
        "search EPC ratings and explore possible improvements."
    )

    # Keeping the AI assistant and the original local assistants available
    ai_chat, property_chat, research_chat = st.tabs([
        "AI energy assistant",
        "My property (offline)",
        "General energy research"
    ])

    with ai_chat:
        render_ai_assistant(summary)

    with property_chat:
        render_property_assistant(summary)

    with research_chat:
        render_energy_search(data_path, summary)

    st.divider()

    st.subheader("Need Personalised Energy Advice?")

    st.write(
        "For guidance specific to your home, speak to a qualified "
        "energy adviser or use the Home Energy Scotland service."
    )

    st.markdown(
        "[Visit Home Energy Scotland]"
        "(https://www.homeenergyscotland.org/)"
    )


# WEBSITE FOOTER

st.divider()

footer1, footer2 = st.columns(2)

with footer1:

    st.markdown("**Scottish Energy Intelligence**")

    st.caption(
        f"Research source: Scottish Government domestic EPC data ({summary['analysis_period']}). "
        "Property lookup: Scottish EPC Data API."
    )

with footer2:

    st.markdown(
        "[GitHub Repository]"
        "(https://github.com/Gaurav1134/Scottish-Energy-Intelligence-)"
    )

    st.caption("Research and Educational Application")
