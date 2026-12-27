from pathlib import Path
import tomllib
import requests

# locating the main project directory
root = Path(__file__).resolve().parents[1]

# finding the API credentials file
secrets_path = root / ".streamlit" / "secrets.toml"

# reading the stored credentials
with open(secrets_path, "rb") as file:
    config = tomllib.load(file)

username = config["epc_api"]["username"]
password = config["epc_api"]["password"]

# connecting to the Scottish EPC database
url = "https://api.epcdata.scot/ew-compatible"

# using a test postcode to check the API
params = {
    "postcode": "G12 8QQ",
    "limit": 5
}

try:

    # sending the request with authentication
    response = requests.get(
        url,
        params=params,
        auth=(username, password),
        headers={"Accept": "application/json"},
        timeout=30
    )

    # checking whether the request was successful
    print("Status code:", response.status_code)

    if response.status_code == 200:

        data = response.json()

        print("Connection successful.")

        # checking the structure of the returned information
        if isinstance(data, dict):
            print("Available fields:", list(data.keys()))

        elif isinstance(data, list):
            print("Records returned:", len(data))

    elif response.status_code in (401, 403):
        print("Authentication or permission failed.")

    elif response.status_code == 429:
        print("API request limit reached.")

    else:
        print("API request unsuccessful.")

except requests.exceptions.RequestException:
    print("Unable to connect to the API.")

except ValueError:
    print("Invalid JSON response.")