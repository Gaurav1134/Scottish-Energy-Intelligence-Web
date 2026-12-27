"""Property-aware answers for the Scottish Energy Intelligence Streamlit app."""

import hashlib
import json
import math
import re
from statistics import mean

import streamlit as st


SOURCE = (
    "Source: Scottish EPC Data API (Scottish Government EPC data). "
    "Recorded assessments may not reflect later improvements."
)
REGISTER = "https://www.scottishepcregister.org.uk/"
GUIDANCE = "https://www.homeenergyscotland.org/"

MISSING = {"", "none", "nan", "null", "not available", "n/a", "unknown"}


def available(value):
    return value is not None and str(value).strip().lower() not in MISSING


def number(value):
    try:
        result = float(str(value).replace(",", "").strip())
        return result if math.isfinite(result) else None
    except (ValueError, TypeError):
        return None


def read_field(record, *keys):
    # The API uses hyphenated names; also accept equivalent underscore names.
    normalised = {
        re.sub(r"[^a-z0-9]", "", str(key).lower()): value
        for key, value in record.items()
    }
    for key in keys:
        value = normalised.get(re.sub(r"[^a-z0-9]", "", key.lower()))
        if available(value):
            return value
    return "Not available"


def display(value):
    return str(value) if available(value) else "Not available"


def postcode_key(value):
    return re.sub(r"\s+", "", str(value).upper())


def property_identity(record):
    value = read_field(record, "building-reference-number", "uprn")
    if available(value):
        return ("id", str(value))
    address = read_field(record, "address")
    if not available(address):
        address = " ".join(
            str(read_field(record, key))
            for key in ("address1", "address2", "address3")
            if available(read_field(record, key))
        )
    if available(address):
        return ("address", " ".join(address.upper().split()))
    return None


def selected_context(state):
    # Read the same session information created by property_page.py.
    details = state.get("selected_epc_property") or {}
    results = state.get("epc_search_results") or {}
    records = results.get("properties") or []
    index = state.get("epc_property_choice")

    if not details:
        return {}, {}, [], None, None, False

    raw = {}
    if isinstance(index, int) and 0 <= index < len(records):
        candidate = records[index]
        if isinstance(candidate, dict):
            raw = candidate

    return details, raw, records, index, results.get("postcode"), results.get("complete", False)


def local_comparison(details, raw, records, index, postcode, complete):
    own_score = number(details.get("Current efficiency score"))

    if own_score is None:
        return "Your recorded current EPC score is unavailable, so I cannot calculate the comparison."

    if not postcode or not raw:
        return "Select a property from Property Search first so I can use its postcode results."

    selected_id = property_identity(raw)
    if selected_id is None:
        return "The selected record lacks a usable property identifier, so I cannot safely exclude duplicate assessments."

    seen = {selected_id}
    scores = []

    # Compare only identifiable, distinct records with the exact same postcode.
    for position, record in enumerate(records):
        if position == index or not isinstance(record, dict):
            continue
        record_postcode = read_field(record, "postcode", "post-code")
        if not available(record_postcode) or postcode_key(record_postcode) != postcode_key(postcode):
            continue

        identity = property_identity(record)
        if identity is None or identity in seen:
            continue

        score = number(read_field(record, "current-energy-efficiency"))
        if score is None:
            continue

        seen.add(identity)
        scores.append(score)

    if len(scores) < 5:
        return (
            f"Only {len(scores)} other distinct records with usable EPC scores "
            "were returned for this postcode. I need at least five for a "
            "postcode comparison; I will not invent a neighbourhood average."
        )

    average = mean(scores)
    difference = own_score - average
    coverage = (
        "The lookup was capped or incomplete, so the returned records may be a partial sample."
        if not complete else
        "This is the set of usable records returned by the lookup, not a census of all homes."
    )
    direction = "above" if difference > 0 else "below" if difference < 0 else "equal to"
    difference_text = (
        f"{abs(difference):.1f} EPC points {direction} the returned-record mean"
        if difference else "equal to the returned-record mean"
    )

    return (
        f"**Postcode comparison: {postcode}**\n\n"
        f"- Your recorded EPC score: **{own_score:g}**\n"
        f"- Other distinct records with numeric scores: **{len(scores)}**\n"
        f"- Mean score of those records: **{average:.1f}**\n"
        f"- Your score is {difference_text}.\n\n"
        f"{coverage} Different assessment dates and property types limit comparability."
    )


def research_comparison(details, summary):
    score = number(details.get("Current efficiency score"))
    baseline = number(summary.get("mean_current_epc"))
    period = summary.get("analysis_period", "the research period")
    count = summary.get("total_assessments")

    if baseline is None:
        return "The research mean EPC score is unavailable."

    count_number = number(count)
    count_text = f"{int(count_number):,} assessments" if count_number is not None else "the exported assessments"
    result = (
        f"The project’s {period} dataset contains {count_text} and has a "
        f"mean current EPC score of **{baseline:.2f}**."
    )
    if score is not None:
        difference = score - baseline
        if abs(difference) < 0.005:
            result += f" Your recorded score of **{score:g}** equals that mean to two decimal places."
        else:
            direction = "higher" if difference > 0 else "lower"
            result += (
                f" Your recorded score of **{score:g}** is "
                f"**{abs(difference):.2f} points {direction}**."
            )

    return result + (
        "\n\nThis is a comparison with the project's analysed assessment sample, "
        "not an official current Scotland-wide average."
    )


def energy_profile(details, raw):
    fields = [
        "Property type", "Current EPC rating", "Potential EPC rating",
        "Current efficiency score", "Potential efficiency score",
        "Floor area (m²)", "Energy consumption", "Wall description",
        "Roof description", "Heating description", "Inspection date",
        "Lodgement date"
    ]
    lines = [f"- **{label}:** {display(details.get(label))}" for label in fields]
    return "### Recorded property profile\n\n" + "\n".join(lines)


def improvement_options(details):
    lines = [
        "These are checks to discuss with an energy adviser, not an official retrofit specification:",
        "- **Walls:** " + display(details.get("Wall description")) + ". Check whether insulation upgrades are suitable.",
        "- **Roof:** " + display(details.get("Roof description")) + ". Ask an adviser to assess insulation and ventilation.",
        "- **Heating:** " + display(details.get("Heating description")) + ". Discuss suitable heating controls and system options."
    ]
    current = number(details.get("Current efficiency score"))
    potential = number(details.get("Potential efficiency score"))
    if current is not None and potential is not None:
        lines.append(
            f"- Recorded potential minus current EPC score: **{potential-current:+g} points**. "
            "This is a modelled potential, not a guaranteed improvement."
        )
    lines.append(
        f"Check the official [EPC and recommendations report]({REGISTER}) and seek "
        f"individual advice from [Home Energy Scotland]({GUIDANCE})."
    )
    return "\n\n".join(lines)


def answer_property_question(question, details, raw, records, index, postcode, complete, summary, previous_topic=""):
    # Every branch uses actual selected data or clearly labelled general guidance.
    q = " ".join(question.lower().split())
    if not q:
        return "Enter a question about your property.", previous_topic

    # Never assume a newly supplied postcode refers to the selected home.
    entered = re.search(r"(?i)\b([a-z]{1,2}\d[a-z\d]?\s*\d[a-z]{2})\b", question)
    if entered and (not postcode or postcode_key(entered.group(1)) != postcode_key(postcode)):
        return (
            "Open **Property Search**, enter that postcode and confirm the exact address. "
            "I will use the newly selected EPC record after you confirm it.",
            "lookup",
        )

    if re.search(r"\b(find|search|look up|lookup)\b.{0,50}\b(address|property|certificate|postcode|house|flat)\b", q):
        return (
            "Use **Property Search** to enter the postcode and select the correct address. "
            "A postcode alone may identify multiple homes; I won't guess which is yours.",
            "lookup",
        )

    if not details:
        if any(term in q for term in ("research", "dataset", "scotland average", "national average")):
            return research_comparison({}, summary), "research"
        return (
            "No property is selected yet. Open **Property Search**, enter your postcode "
            "and select your address first. I can then answer using that record.",
            "lookup",
        )

    if q in {"why", "why?", "explain", "explain more", "tell me more", "what does that mean", "what does that mean?"}:
        followups = {
            "rating": "EPC ratings summarise assessed building energy performance; they do not measure your actual household bill.",
            "potential": "Potential ratings estimate what might be achievable through recommended measures. They are not guaranteed.",
            "local": "The average uses only other matched records with available scores. Housing types and assessment dates may differ.",
            "research": "The reference is the project's Q3 2025 analysis when that is the period in the summary, not the entire current housing stock.",
            "improvements": "The certificate descriptions identify areas to investigate, but an installer or adviser must assess suitability, costs and safety.",
            "cost": "EPC energy cost estimates use assumptions and are not your actual measured energy bills.",
        }
        return followups.get(previous_topic, "Which part would you like explained: EPC rating, potential improvement, property features or comparison?"), previous_topic

    if any(term in q for term in ("neighbour", "neighbor", "postcode average", "local average", "same postcode", "nearby", "my area", "my postcode", "locally")) or ("compare" in q and "postcode" in q):
        return local_comparison(details, raw, records, index, postcode, complete), "local"

    if any(term in q for term in ("scotland average", "scottish average", "national average", "research", "dataset", "benchmark")) or ("compare" in q and "scotland" in q):
        return research_comparison(details, summary), "research"

    if "compare" in q and not any(term in q for term in ("current", "potential", "before", "after")):
        return "Would you like to compare your EPC with other records in the same postcode or with the project's research average?", "comparison"

    if any(term in q for term in ("grant", "funding", "subsidy", "government scheme", "financial help")):
        return (
            "I cannot confirm grant eligibility from an EPC alone. "
            f"Check current support and eligibility with [Home Energy Scotland]({GUIDANCE}). "
            "I will not invent an award amount or eligibility decision.",
            "funding",
        )

    if any(term in q for term in ("bill", "cost", "saving", "save money", "price", "payback", "£", "pound")):
        heating = read_field(raw, "heating-cost-current")
        hot_water = read_field(raw, "hot-water-cost-current")
        lighting = read_field(raw, "lighting-cost-current")
        total = read_field(raw, "3-yr-energy-cost-current")
        savings = read_field(raw, "3-yr-energy-savings-potential")
        lines = [
            ("Current heating cost field", heating),
            ("Current hot-water cost field", hot_water),
            ("Current lighting cost field", lighting),
            ("Recorded 3-year energy cost", total),
            ("Recorded 3-year potential savings", savings),
        ]
        available_lines = [f"- {name}: **{value}**" for name, value in lines if available(value)]

        if not available_lines:
            return (
                "No supported energy-cost or savings fields are available in the selected API record. "
                "I cannot calculate your actual bill or guaranteed savings without further information.",
                "cost",
            )

        return (
            "Available EPC cost estimates (as returned by the API):\n\n"
            + "\n".join(available_lines)
            + "\n\nThese are assessment estimates, not your meter readings or current tariff. "
            "Check the certificate for the relevant units, assumptions and cost period.",
            "cost",
        )

    if any(term in q for term in ("improv", "retrofit", "upgrad", "recommend", "what should", "problem", "solution", "heat pump", "solar")):
        return improvement_options(details), "improvements"

    if any(term in q for term in ("potential", "difference", "how much better", "increase")):
        current = number(details.get("Current efficiency score"))
        potential = number(details.get("Potential efficiency score"))
        answer = (
            f"- Recorded current EPC: **{display(details.get('Current EPC rating'))}**\n"
            f"- Recorded potential EPC: **{display(details.get('Potential EPC rating'))}**\n"
            f"- Current score: **{display(details.get('Current efficiency score'))}**\n"
            f"- Potential score: **{display(details.get('Potential efficiency score'))}**"
        )
        if current is not None and potential is not None:
            answer += f"\n- Potential score difference: **{potential-current:+g} points**"
        return answer + "\n\nPotential is an assessed estimate, not a guarantee.", "potential"

    if any(term in q for term in ("everything", "overview", "summary", "all details", "tell me about", "property profile")):
        return energy_profile(details, raw), "profile"

    specific = [
        (("wall",), "Wall description"),
        (("roof", "loft", "attic"), "Roof description"),
        (("heating", "boiler"), "Heating description"),
        (("floor area", "size", "square metre", "square meter", "m²"), "Floor area (m²)"),
        (("property type", "house type", "dwelling type"), "Property type"),
        (("inspection", "assess date", "assessed when", "certificate date"), "Inspection date"),
        (("lodgement", "lodged"), "Lodgement date"),
        (("consumption", "energy use", "kwh"), "Energy consumption"),
    ]
    matched = [label for terms, label in specific if any(term in q for term in terms)]
    if matched:
        return "\n".join(f"- **{label}:** {display(details.get(label))}" for label in matched), "features"

    if any(term in q for term in ("carbon", "co2", "emission")):
        per_area = read_field(raw, "co2-emiss-curr-per-floor-area")
        total = read_field(raw, "co2-emissions-current")
        return (
            f"- Recorded CO₂ emissions per floor area: **{display(per_area)}**\n"
            f"- Recorded current CO₂ emissions (total field): **{display(total)}**\n\n"
            "These fields are kept separate; check the certificate for units and assessment assumptions."
        ), "emissions"

    if any(term in q for term in ("epc", "rating", "score", "efficient", "good", "bad")):
        rating = display(details.get("Current EPC rating"))
        score = display(details.get("Current efficiency score"))
        return (
            f"The selected property has a recorded current EPC rating of **{rating}**, "
            f"with an efficiency score of **{score}**. "
            "This is certificate data, not a prediction from the project's machine learning model."
        ), "rating"

    return (
        "I cannot reliably answer that question using the available EPC fields. "
        "Try asking about the EPC rating, potential score, energy consumption, "
        "wall or roof description, costs, or postcode comparison. "
        "For broader research questions, use the General energy research tab.",
        "unknown",
    )


def render_property_assistant(summary):
    st.subheader("Ask about your property")
    st.caption("Answers use the selected recorded EPC and the project's research summary. No external AI service is used.")

    details, raw, records, index, postcode, complete = selected_context(st.session_state)

    # A changed property starts a fresh conversation so answers cannot mix homes.
    context_key = hashlib.sha256(
        json.dumps([details, raw], sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()

    if st.session_state.get("property_chat_context") != context_key:
        st.session_state["property_chat_context"] = context_key
        st.session_state["property_chat_messages"] = []
        st.session_state["property_chat_topic"] = ""

    if details:
        cols = st.columns(3)
        cols[0].metric("Current EPC", display(details.get("Current EPC rating")))
        cols[1].metric("Potential EPC", display(details.get("Potential EPC rating")))
        cols[2].metric("Current score", display(details.get("Current efficiency score")))
        st.caption("Selected property loaded from Property Search. Change or clear your selection there.")
    else:
        st.info("Select your property in the Property Search tab to personalise the conversation.")

    if st.button("Clear property conversation", key="property_chat_clear"):
        st.session_state["property_chat_messages"] = []
        st.session_state["property_chat_topic"] = ""

    messages = st.session_state.setdefault("property_chat_messages", [])
    quick_question = None
    questions = [
        ("Property summary", "Tell me everything about my property."),
        ("Compare locally", "How does my home compare with other records in my postcode?"),
        ("Improvements", "How can I improve my energy efficiency?"),
    ]
    for column, (label, question) in zip(st.columns(3), questions):
        if column.button(label, key="property_quick_" + label):
            quick_question = question

    for message in messages:
        with st.chat_message(message["role"]):
            if message["role"] == "user":
                st.text(message["content"])
            else:
                st.markdown(message["content"])

    typed_question = st.chat_input(
        "Ask about your selected property",
        key="property_chat_input"
    )
    question = typed_question or quick_question

    if question:
        # Session-only history; do not write addresses or questions to disk.
        question = str(question).strip()[:1000]
        answer, topic = answer_property_question(
            question, details, raw, records, index, postcode, complete,
            summary, st.session_state.get("property_chat_topic", "")
        )

        if details:
            answer += "\n\n" + SOURCE

        with st.chat_message("user"):
            st.text(question)
        with st.chat_message("assistant"):
            st.markdown(answer)

        st.session_state["property_chat_topic"] = topic
        messages.extend([
            {"role": "user", "content": question},
            {"role": "assistant", "content": answer}
        ])
        # Cap stored history for the session.
        st.session_state["property_chat_messages"] = messages[-30:]

    st.caption(
        "Property-specific answers rely on available record fields. "
        "They are not an official EPC assessment or a guaranteed retrofit outcome."
    )
