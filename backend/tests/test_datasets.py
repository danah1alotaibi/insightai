import io

import openpyxl
import pandas as pd
import pytest

from app.services import analytics, demo_data
from app.services.ingest import IngestError, parse_file
from app.services.mapping import suggest_mapping
from app.services.profiling import apply_cleaning, profile

SALES = b"""Order No,Sale Date,Total Sales,Cost,City,Zip
A1,2025-01-10,100,60,Riyadh,00123
A2,2025-01-20,"1,200.50",900,Jeddah,00456
A3,2025-02-05,300,,Riyadh,00123
A4,2025-02-15,,50,,00789
A4,2025-02-15,,50,,00789
"""


def types(table):
    return {c["name"]: c["type"] for c in table.columns}


# --- reading files -------------------------------------------------------------------


def test_types_are_detected_without_known_column_names():
    table = parse_file("x.csv", SALES)
    assert types(table) == {
        "Order No": "identifier",
        "Sale Date": "date",
        "Total Sales": "numeric",
        "Cost": "numeric",
        "City": "category",
        "Zip": "category",  # leading zeros mean it is a code, not a number
    }
    assert table.frame["Total Sales"][1] == 1200.50
    assert table.frame["Zip"][0] == "00123"


def test_arabic_headers_digits_and_windows_encoding():
    text = "التاريخ;المبيعات;المدينة\n٢٠٢٥-٠١-٠٥;١٢٣٫٥;الرياض\n٢٠٢٥-٠١-٠٦;٢٠٠;جدة\n"
    table = parse_file("x.csv", text.encode("utf-8-sig"))
    assert table.frame["المبيعات"].tolist() == [123.5, 200]
    assert suggest_mapping(table.columns) == {
        "date": "التاريخ",
        "revenue": "المبيعات",
        "region": "المدينة",
    }
    windows = "المدينة,المبيعات\nالرياض,5\nجدة,6\n".encode("cp1256")
    assert parse_file("x.csv", windows).frame["المدينة"][0] == "الرياض"


def test_day_first_dates_and_ambiguity_warning():
    clear = parse_file("x.csv", b"d,v\n03/04/2025,1\n25/04/2025,2\n")
    assert clear.frame["d"][0] == pd.Timestamp(2025, 4, 3)
    assert "ambiguous_dates" not in clear.warnings
    american = parse_file("x.csv", b"d,v\n03/04/2025,1\n04/25/2025,2\n")
    assert american.frame["d"][0] == pd.Timestamp(2025, 3, 4)
    assert "ambiguous_dates" in parse_file("x.csv", b"d,v\n03/04/2025,1\n").warnings


def test_bad_values_are_counted_and_european_decimals_are_not_misread():
    rows = "\n".join(["5"] * 30 + ["oops"])
    column = parse_file("x.csv", f"v\n{rows}\n".encode()).columns[0]
    assert (column["type"], column["invalid"]) == ("numeric", 1)
    assert types(parse_file("x.csv", b"a;v\nx;12,5\ny;13,5\n"))["v"] != "numeric"


def test_excel_file():
    book = openpyxl.Workbook()
    book.active.append(["Date", "Revenue"])
    book.active.append([pd.Timestamp(2025, 1, 2).to_pydatetime(), 10.5])
    buffer = io.BytesIO()
    book.save(buffer)
    table = parse_file("x.xlsx", buffer.getvalue())
    assert types(table) == {"Date": "date", "Revenue": "numeric"}


@pytest.mark.parametrize(
    ("name", "content", "code"),
    [
        ("x.exe", b"a,b\n1,2", "file_type"),
        ("x.csv", b"PK\x03\x04zip", "file_type"),
        ("x.xlsx", b"not a workbook", "file_unreadable"),
        ("x.csv", b"  ", "file_empty"),
        ("x.csv", b"a,b\n", "no_rows"),
        ("x.csv", b"a\n" + b"1\n" * 100_001, "too_many_rows"),
        ("x.csv", (",".join(f"c{i}" for i in range(101)) + "\n1").encode(), "too_many_columns"),
    ],
)
def test_bad_files_are_rejected(name, content, code):
    with pytest.raises(IngestError) as error:
        parse_file(name, content)
    assert error.value.code == code


def test_mapping_prefers_the_specific_role():
    columns = [
        {"name": n, "type": t}
        for n, t in [
            ("Product Category", "category"),
            ("Product", "category"),
            ("Unit Price", "numeric"),
            ("Profit Margin %", "numeric"),
            ("Units Sold", "numeric"),
        ]
    ]
    assert suggest_mapping(columns) == {
        "category": "Product Category",
        "product": "Product",
        "units": "Units Sold",
    }


# --- profiling and cleaning ----------------------------------------------------------


def test_profile_and_cleaning():
    table = parse_file("x.csv", SALES)
    result = profile(table.frame, table.columns)
    assert result["duplicate_rows"] == 1
    assert result["missing_cells"] == 5
    assert result["quality"]["uniqueness"] == pytest.approx(4 / 5)

    assert len(apply_cleaning(table.frame, {"drop_duplicates": True})) == 4
    assert len(apply_cleaning(table.frame, {"numeric_missing": "drop"})) == 2
    filled = apply_cleaning(table.frame, {"numeric_missing": "median", "text_missing": "label"})
    assert filled["Total Sales"][3] == 300
    assert filled["City"][3] == "Unknown"
    assert table.frame["City"].isna().sum() == 2  # the original is untouched


# --- analytics -----------------------------------------------------------------------

MAPPING = {"date": "d", "revenue": "r", "expenses": "e", "region": "c"}


def frame(rows):
    data = pd.DataFrame(rows, columns=["d", "r", "e", "c"])
    data["d"] = pd.to_datetime(data["d"])
    return data


def kpi(result, key):
    return next(k for k in result["kpis"] if k["key"] == key)


def test_kpis_comparison_and_breakdown():
    data = frame(
        [
            ("2025-01-01", 100.0, 50.0, "A"),
            ("2025-01-31", 100.0, 70.0, "B"),
            ("2025-02-01", 300.0, 150.0, "A"),
            ("2025-02-28", None, 40.0, "B"),
        ]
    )
    result = analytics.analyse(
        data, MAPPING, pd.Timestamp("2025-02-01").date(), pd.Timestamp("2025-02-28").date()
    )
    assert result["comparison"] == {"start": "2025-01-04", "end": "2025-01-31"}
    assert kpi(result, "revenue") == {
        "key": "revenue",
        "value": 300,
        "previous": 100,
        "change": 2.0,
    }
    # The row without revenue must not lower the margin.
    assert kpi(result, "margin")["value"] == 0.5
    assert kpi(result, "margin")["change"] == pytest.approx(0.2)
    assert result["breakdowns"]["region"]["items"][0]["label"] == "A"
    assert "missing_measures" in result["notes"]


def test_no_growth_is_shown_without_enough_history():
    data = frame([("2025-01-01", 1.0, 1.0, "A"), ("2025-03-01", 5.0, 1.0, "A")])
    result = analytics.analyse(data, MAPPING)
    assert result["comparison"] is None and kpi(result, "revenue")["change"] is None
    assert [m["month"] for m in result["monthly"]] == ["2025-01", "2025-02", "2025-03"]
    assert result["monthly"][1]["revenue"] is None  # no sales is a gap, not an invented zero
    assert result["monthly"][2]["partial"] is True


def test_unsupported_metrics_are_left_out():
    data = frame([("2025-01-01", 1.0, 1.0, "A")])
    result = analytics.analyse(data, {"revenue": "r"})
    assert [k["key"] for k in result["kpis"]] == ["revenue", "rows"]
    assert result["monthly"] == [] and result["breakdowns"] == {}


# --- demo data -----------------------------------------------------------------------


def test_demo_data_matches_its_description():
    data, planted = demo_data.generate()
    assert len(data) == 10_000
    assert data["Date"].dt.to_period("M").nunique() == 24
    assert set(data["Region"]) == {"Riyadh", "Jeddah", "Makkah", "Dammam", "Madinah"}
    assert data["Revenue (SAR)"].isna().sum() >= 60
    assert data.duplicated().sum() == 15
    assert (planted["type"] == "abnormal_transaction").sum() == 25
    assert demo_data.demo_csv() == demo_data.demo_csv()


# --- API ----------------------------------------------------------------------------


@pytest.fixture
def signed_in(client):
    def _sign_in(email):
        body = {"email": email, "full_name": "Test", "password": "Str0ngPassw0rd"}
        token = client.post("/api/v1/auth/register", json=body).json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    return _sign_in


def test_upload_to_dashboard_flow(client, signed_in):
    auth = signed_in("a@example.com")
    url = "/api/v1/datasets"
    created = client.post(f"{url}/upload", files={"file": ("sales.csv", SALES)}, headers=auth)
    assert created.status_code == 201
    dataset = created.json()
    assert dataset["mapping"]["revenue"] == "Total Sales"
    one = f"{url}/{dataset['id']}"

    result = client.get(f"{one}/profile", headers=auth).json()
    assert result["preview"][0][:3] == ["A1", "2025-01-10", 100.0]
    client.put(f"{one}/cleaning", json={"drop_duplicates": True}, headers=auth)
    assert client.get(f"{one}/profile", headers=auth).json()["rows"] == 4

    wrong = client.put(f"{one}/mapping", json={"mapping": {"revenue": "City"}}, headers=auth)
    assert (wrong.status_code, wrong.json()["detail"]) == (422, "mapping_wrong_type")
    fine = {"mapping": {"revenue": "Total Sales", "region": "City"}, "currency": "SAR"}
    assert client.put(f"{one}/mapping", json=fine, headers=auth).json()["currency"] == "SAR"

    body = {"filters": {"region": ["Riyadh"]}}
    shown = client.post(f"{one}/analytics", json=body, headers=auth).json()
    assert kpi(shown, "revenue")["value"] == 400
    assert client.delete(one, headers=auth).status_code == 204
    assert client.get(url, headers=auth).json() == []


def test_every_dataset_route_is_private(client, signed_in):
    owner, other = signed_in("a@example.com"), signed_in("b@example.com")
    dataset = client.post("/api/v1/datasets/demo", headers=owner).json()
    assert dataset["is_synthetic"] and dataset["row_count"] == 10_000
    assert client.post("/api/v1/datasets/demo", headers=owner).json()["id"] == dataset["id"]
    one = f"/api/v1/datasets/{dataset['id']}"
    calls = [
        ("GET", one, None),
        ("GET", f"{one}/profile", None),
        ("GET", f"{one}/options", None),
        ("POST", f"{one}/analytics", {}),
        ("PUT", f"{one}/mapping", {"mapping": {}}),
        ("PUT", f"{one}/cleaning", {}),
        ("DELETE", one, None),
    ]
    for method, path, body in calls:
        assert client.request(method, path, json=body, headers=other).status_code == 404, path
        assert client.request(method, path, json=body).status_code == 401, path


def test_oversized_upload_is_refused(client, signed_in):
    auth = signed_in("a@example.com")
    for size in (10 * 1024 * 1024 + 1, 12 * 1024 * 1024):
        files = {"file": ("big.csv", b"a" * size)}
        response = client.post("/api/v1/datasets/upload", files=files, headers=auth)
        assert (response.status_code, response.json()["detail"]) == (413, "file_too_large")
