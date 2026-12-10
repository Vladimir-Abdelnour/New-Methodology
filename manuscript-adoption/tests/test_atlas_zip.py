from evload.adoption.atlas_zip import aggregate_atlas_csv

HEADER = (
    "State,ZIP Code,Registration Date,Vehicle Make,Vehicle Model,Vehicle Model Year,"
    "Drivetrain Type,Vehicle GVWR Class,Vehicle GVWR Category,Vehicle Count,"
    "DMV Snapshot ID,DMV Snapshot (Date),Latest DMV Snapshot Flag\n"
)


def _row(zip_code, drivetrain, category, count, snapshot_id, snapshot_date):
    return (
        f'"VT","{zip_code}","1/1/2023","TESLA","MODEL 3","2023","{drivetrain}","1",'
        f'"{category}",{count},{snapshot_id},"DMV Snapshot ({snapshot_date})",False\n'
    )


def test_year_end_snapshot_keeps_bev_light_duty(tmp_path):
    text = HEADER
    text += _row("05401", "BEV", "Light-Duty (Class 1-2A)", 2, 1, "1/1/2023")
    text += _row("05401", "BEV", "Light-Duty (Class 1-2A)", 3, 1, "1/1/2023")
    text += _row("05401", "BEV", "Light-Duty (Class 1-2A)", 4, 2, "6/1/2023")
    text += _row("05401", "PHEV", "Light-Duty (Class 1-2A)", 9, 2, "6/1/2023")
    text += _row("05401", "BEV", "Heavy-Duty Vehicle (Class 7 – 8)", 8, 2, "6/1/2023")
    text += _row("05452", "BEV", "Light-Duty (Class 1-2A)", 7, 2, "6/1/2023")
    text += _row("05401", "BEV", "Light-Duty (Class 1-2A)", 1, 3, "12/1/2022")
    path = tmp_path / "VT.csv"
    path.write_text(text, encoding="utf-8")
    panel, stats = aggregate_atlas_csv(path, "VT")
    got = {(row.year, row.zip5): int(row.EV_parent) for row in panel.itertuples()}
    assert got == {(2023, "05401"): 4, (2023, "05452"): 7, (2022, "05401"): 1}
    assert set(panel["source_state"]) == {"Vermont"}
    assert set(panel.loc[panel["year"] == 2023, "snapshot_date"]) == {"2023-06-01"}
    assert stats["dropped_not_bev"] == 1
    assert stats["dropped_not_light"] == 1
