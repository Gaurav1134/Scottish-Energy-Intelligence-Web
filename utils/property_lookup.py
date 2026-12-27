from pathlib import Path
import tomllib
import re
import requests
import time

# locating the project directory
ROOT = Path(__file__).resolve().parents[1]

API_URL = "https://api.epcdata.scot/ew-compatible"


# reading the API credentials from the configuration file
def load_credentials():

    secrets_path = ROOT / ".streamlit" / "secrets.toml"

    with open(secrets_path, "rb") as file:
        config = tomllib.load(file)

    return (
        config["epc_api"]["username"],
        config["epc_api"]["password"]
    )


# correcting the postcode format before searching
def normalise_postcode(postcode):

    postcode = re.sub(r"\s+", "", postcode.upper())

    if not re.fullmatch(r"[A-Z]{1,2}\d[A-Z\d]?\d[A-Z]{2}", postcode):
        raise ValueError("Please enter a valid UK postcode.")

    return postcode[:-3] + " " + postcode[-3:]


# handling different possible response structures
def extract_records(data):

    if isinstance(data, list):
        return data

    if isinstance(data, dict):

        for key in ["rows", "results", "data", "records", "items"]:

            if isinstance(data.get(key), list):
                return data[key]

    raise ValueError("Unexpected API response structure.")


# retrieving available properties for the postcode
def lookup_properties(postcode):

    postcode = normalise_postcode(postcode)

    username, password = load_credentials()

    properties = []

    cursor = None
    seen_cursors = set()

    # limiting the number of requests during each search
    for page in range(3):

        params = {
            "postcode": postcode,
            "limit": 100
        }

        # requesting the next page when more results exist
        if cursor:
            params["cursor"] = cursor

        response = requests.get(
            API_URL,
            params=params,
            auth=(username, password),
            headers={"Accept": "application/json"},
            timeout=30
        )

        # checking whether the API request was successful
        if response.status_code != 200:
            raise RuntimeError(
                f"Property search failed: HTTP {response.status_code}"
            )

        data = response.json()

        records = extract_records(data)

        # keeping records that match the requested postcode
        for record in records:

            if not isinstance(record, dict):
                continue

            record_postcode = (
                record.get("postcode")
                or record.get("post-code")
            )

            if record_postcode:

                try:
                    if normalise_postcode(record_postcode) != postcode:
                        continue
                except ValueError:
                    continue

            properties.append(record)

        # checking whether another page is available
        metadata = data.get("_meta", {}) if isinstance(data, dict) else {}

        cursor = (metadata or {}).get("cursor")

        if not cursor or not records:
            return properties, True

        # avoiding repeated requests for the same page
        if cursor in seen_cursors:
            return properties, False

        seen_cursors.add(cursor)

        time.sleep(1.1)

    # indicating that additional results may still be available
    return properties, False


# returning the property address for selection
def get_address(record):

    if record.get("address"):
        return record["address"]

    parts = [
        record.get("address1"),
        record.get("address2"),
        record.get("address3")
    ]

    address = ", ".join(str(part) for part in parts if part)

    return address or "Address unavailable"


# selecting the recorded energy information
def get_property_details(record):

    details = {
        "Property address": get_address(record),
        "Postcode": record.get("postcode"),
        "Property type": record.get("property-type"),
        "Current EPC rating": record.get("current-energy-rating"),
        "Potential EPC rating": record.get("potential-energy-rating"),
        "Current efficiency score": record.get("current-energy-efficiency"),
        "Potential efficiency score": record.get("potential-energy-efficiency"),
        "Floor area (m²)": record.get("total-floor-area"),
        "Energy consumption": record.get("energy-consumption-current"),
        "Wall description": record.get("walls-description"),
        "Roof description": record.get("roof-description"),
        "Heating description": record.get("mainheat-description"),
        "Inspection date": record.get("inspection-date"),
        "Lodgement date": record.get("lodgement-date")
    }

    # keeping missing information visible instead of inventing values
    return {
        name: value if value is not None and value != "" else "Not available"
        for name, value in details.items()
    }


# testing the property search independently
if __name__ == "__main__":

    try:

        postcode = input("Enter a Scottish postcode: ")

        properties, complete = lookup_properties(postcode)

        print("\nProperties found:", len(properties))

        if not complete:
            print("Additional records may be available.")

        if properties:

            print("\nAvailable properties:\n")

            # displaying addresses for manual property selection
            for index, record in enumerate(properties, start=1):

                print(f"{index}. {get_address(record)}")

            selected = int(input("\nSelect property number: "))

            if 1 <= selected <= len(properties):

                record = properties[selected - 1]

                details = get_property_details(record)

                print("\nProperty Energy Assessment")
                print("-" * 40)

                for name, value in details.items():

                    print(f"{name}: {value}")

                print("\nSource: Scottish EPC Data API")
                print("Verify official certificates using the Scottish EPC Register.")

            else:
                print("Invalid property selection.")

        else:
            print("No matching records were found in the returned data.")

    except (ValueError, RuntimeError, OSError, KeyError) as error:

        print("Error:", error)

    except requests.exceptions.RequestException:

        print("Unable to connect to the Scottish EPC API.") 