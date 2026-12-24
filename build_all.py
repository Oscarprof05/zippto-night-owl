"""One command to rebuild everything from the official dataset.

  python build_all.py

1. Downloads the dataset zip from the AccioJob link into data/ (skipped if already there)
2. Cleans the data and answers the 12 questions   (sql/01, sql/02)
3. Experiment readout                            (analysis/experiment.py)
4. Bonus analyses                                (analysis/bonus_night_users_day.py, analysis/forecast.py)
5. Unit economics + dashboard data               (sql/03, analysis/export_dashboard_data.py)
"""
import io, os, runpy, sys, urllib.request, zipfile

DATA_URL = os.environ.get("ZIPPTO_DATA_URL") or ("https://d2ufls9ug2ki79.cloudfront.net/uploaded/"
            "1797833337810-zippto_night_owl_v1.1.zip")
NEEDED = ["orders.csv", "customers.csv", "stores.csv", "riders.csv",
          "experiment_assignment.csv", "cost_rider_by_hour.csv", "cost_sheet.json"]


def fetch_data(local_zip=None):
    os.makedirs("data", exist_ok=True)
    if all(os.path.exists(os.path.join("data", f)) for f in NEEDED):
        return
    raw = open(local_zip, "rb").read() if local_zip else urllib.request.urlopen(DATA_URL, timeout=120).read()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for member in z.namelist():
            name = os.path.basename(member)
            if name and not member.endswith("/"):
                with open(os.path.join("data", name), "wb") as out:
                    out.write(z.read(member))


def main(local_zip=None):
    here = os.path.dirname(os.path.abspath(__file__))
    os.chdir(here)
    fetch_data(local_zip)
    os.makedirs("outputs", exist_ok=True)
    for script in ["run_answers.py", "analysis/experiment.py",
                   "analysis/bonus_night_users_day.py", "analysis/forecast.py",
                   "analysis/export_dashboard_data.py"]:
        print(f"--- {script}")
        runpy.run_path(script, run_name="__main__")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
