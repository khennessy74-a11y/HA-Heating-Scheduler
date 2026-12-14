"""Export portable YAML grid values for Chromium tests."""
import json
import pathlib
import yaml

root = pathlib.Path(__file__).resolve().parents[1]
result = {}
for name, field in (("heating-control", "status"), ("manage-schedules", "edit")):
    doc = yaml.safe_load((root / "dashboard" / (name + ".yaml")).read_text())
    auto = next(x for x in doc["cards"] if x["type"] == "custom:auto-entities")
    styles = auto["filter"]["include"][0]["options"]["styles"]

    def prop(group, key):
        return next(x[key] for x in styles[group] if key in x)

    field_styles = styles["custom_fields"][field]
    field_area = field if field == "status" else next(
        x["grid-area"] for x in field_styles if "grid-area" in x
    )
    custom = auto["filter"]["include"][0]["options"]["custom_fields"][field]
    result[name] = {
        "field": field,
        "areas": prop("grid", "grid-template-areas"),
        "columns": prop("grid", "grid-template-columns"),
        "rows": prop("grid", "grid-template-rows"),
        "gap": prop("grid", "row-gap"),
        "min_height": prop("card", "min-height"),
        "field_area": field_area,
        "button": custom.get("card", {}).get("icon") if isinstance(custom, dict) else None,
        "mobile_columns": auto["card"].get("layout", {}).get("mediaquery", {})
            .get("(max-width: 600px)", {}).get("grid-template-columns"),
    }
(root / "tests" / "portable-layout.json").write_text(json.dumps(result))
