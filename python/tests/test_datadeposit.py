"""pytest battery for the Python datadeposit package (mirrors stata/tests/datadeposit_battery.do)."""

import json
import os
import pathlib

import numpy as np
import pandas as pd
import pytest

from datadeposit import DepositError, datadeposit, deposit_apply, deposit_use, deposit_verify
from datadeposit import dta, sources

FIX = pathlib.Path(__file__).resolve().parents[2] / "tests" / "fixtures"
SURVEY = str(FIX / "survey_edge.dta")


@pytest.fixture(scope="module")
def survey_deposit(tmp_path_factory):
    out = tmp_path_factory.mktemp("dep") / "sv"
    r = datadeposit(SURVEY, to=str(out), title="Battery survey", quiet=True)
    return out, r


def test_full_deposit_files(survey_deposit):
    out, r = survey_deposit
    assert r["verified"] == "passed"
    assert r["profile"] == "full"
    for f in ["README.md", "MANIFEST.json", "datapackage.json", "data/survey_edge.csv", "data/survey_edge.dta",
              "metadata/survey_edge_variables.csv", "metadata/survey_edge_chars.csv",
              "codebook/survey_edge_codebook.md", "codebook/survey_edge_ddi.xml", "setup/survey_edge_setup.py"]:
        assert (out / f).exists(), f


def test_rds_written_when_r_is_available(survey_deposit):
    from datadeposit import find_rscript
    out, _ = survey_deposit
    if find_rscript() is None:
        pytest.skip("R is not installed on this machine")
    assert (out / "data" / "survey_edge.rds").exists()


def test_no_r_is_reported_not_fatal(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("DATADEPOSIT_RSCRIPT", "none")
    r = datadeposit(SURVEY, to=str(tmp_path / "nor"))
    assert r["verified"] == "passed"
    assert not (tmp_path / "nor" / "data" / "survey_edge.rds").exists()
    assert "install R" in capsys.readouterr().out


def test_item_text_and_notes_survive(survey_deposit):
    out, _ = survey_deposit
    df = deposit_use(str(out))
    m = df.attrs["datadeposit"]
    src = dta.Reader(SURVEY)
    chars = {(v, c): t for v, c, t in src.chars}
    src.close()
    assert m["questions"]["q1"] == chars[("q1", "question")]
    assert len(m["questions"]["q2"]) > 60000
    assert m["notes"]["q1"] == ["Recoded 6 to .r on 2025-01-15.", "Second note on q1"]
    assert m["chars"]["q1"]["_lang_v_es"] == "Confianza en el gobierno local"
    assert m["variable_value_labels"]["q1"][".d"] == "Don't know"
    assert len(m["extended_missing"]["q1"]["d"]) == 26
    assert df["income"].iloc[0] == 0.1 + 0.2
    assert df["comment"].iloc[10] == "CRLF\r\ninside"
    assert df.attrs["file_label"] == 'Survey edge cases: $ `w1\' "Q"'


def test_dta_reader_matches_pyreadstat_values():
    pyreadstat = pytest.importorskip("pyreadstat")
    t = sources.from_dta(SURVEY)
    df, _ = pyreadstat.read_dta(SURVEY)
    for c in t.columns:
        if c.kind == "string":
            assert list(c.values) == list(df[c.name]), c.name
        elif c.kind == "numeric":
            assert np.array_equal(np.asarray(c.values, float), df[c.name].to_numpy(float), equal_nan=True), c.name


def test_dta_writer_round_trip(tmp_path):
    t = sources.from_dta(SURVEY)
    p = tmp_path / "x.dta"
    dta.write(str(p), t)
    u = sources.from_dta(str(p))
    for a, b in zip(t.columns, u.columns):
        assert (a.name, a.stata_type, a.format, a.label, a.value_labels, a.chars) == \
               (b.name, b.stata_type, b.format, b.label, b.value_labels, b.chars)
    assert t.value_label_sets == u.value_label_sets
    assert t.dta_chars == u.dta_chars


def test_verify_detects_tampering(tmp_path):
    out = tmp_path / "t"
    datadeposit(SURVEY, to=str(out), quiet=True, stats=False)
    assert deposit_verify(str(out), quiet=True)["ok"]
    with open(out / "metadata" / "survey_edge_dataset.csv", "a") as fh:
        fh.write('"extra","row"\n')
    assert not deposit_verify(str(out), quiet=True)["ok"]


def test_replace_rules(tmp_path):
    out = tmp_path / "r"
    datadeposit(SURVEY, to=str(out), quiet=True)
    with pytest.raises(DepositError):
        datadeposit(SURVEY, to=str(out), quiet=True)
    datadeposit(SURVEY, to=str(out), replace=True, stats=False, quiet=True)
    assert not (out / "metadata" / "survey_edge_summary.csv").exists()
    other = tmp_path / "keep"
    other.mkdir()
    (other / "keep.txt").write_text("keep me")
    with pytest.raises(DepositError):
        datadeposit(SURVEY, to=str(other), replace=True, quiet=True)
    assert (other / "keep.txt").exists()


def test_size_check_lean_nodata(tmp_path):
    with pytest.raises(DepositError, match="over the"):
        datadeposit(SURVEY, to=str(tmp_path / "b"), max_size_gb=1e-6, quiet=True)
    assert not (tmp_path / "b").exists()
    r = datadeposit(SURVEY, to=str(tmp_path / "b"), max_size_gb=1e-6, on_large="lean", quiet=True)
    assert r["profile"] == "lean" and r["formats"] == ["csv", "dta"]
    assert not (tmp_path / "b" / "data" / "survey_edge.rds").exists()
    r = datadeposit(SURVEY, to=str(tmp_path / "c"), max_size_gb=1e-6, allow_large=True, quiet=True)
    assert r["formats"] == ["csv", "dta", "rds"]
    r = datadeposit(SURVEY, to=str(tmp_path / "n"), nodata=True, quiet=True)
    assert not (tmp_path / "n" / "data" / "survey_edge.csv").exists()
    assert (tmp_path / "n" / "metadata" / "survey_edge_variables.csv").exists()
    with pytest.raises(DepositError):
        datadeposit(SURVEY, to=str(tmp_path / "f"), formats=["dta"], quiet=True)


def test_dataframe_source_and_new_version(tmp_path):
    df = pd.DataFrame({"id": [1, 2, 3], "score (pct)": [1.5, None, 3.25],
                       "grade": pd.Categorical(["A", "B", "A"]), "note": ["x", None, "z"]})
    df.attrs["column_names_to_labels"] = {"score (pct)": "S" * 120}
    r = datadeposit(df, to=str(tmp_path / "d"), name="frame", quiet=True)
    assert r["verified"] == "passed"
    back = deposit_use(str(tmp_path / "d"))
    assert list(back.columns) == ["id", "score (pct)", "grade", "note"]
    assert back.attrs["column_names_to_labels"]["score (pct)"] == "S" * 120
    back["id"] = back["id"] * 10
    r2 = datadeposit(back, changes="ids times ten", quiet=True)
    assert r2["path"].endswith("frame_deposit_v2")
    man = json.load(open(os.path.join(r2["path"], "MANIFEST.json")))
    assert man["version"] == "2"
    assert man["derived_from"]["path"] == os.path.abspath(str(tmp_path / "d"))


def test_apply(tmp_path):
    out = tmp_path / "cb"
    datadeposit(SURVEY, to=str(out), nodata=True, quiet=True)
    p = out / "metadata" / "survey_edge_variables.csv"
    v = pd.read_csv(p, dtype=str, keep_default_na=False)
    v.loc[v.name == "q1", "label"] = "Trust (local)"
    v["new_name"] = np.where(v.name == "zip", "zipcode", "")
    v["drop"] = np.where(v.name == "month", "1", "")
    v.to_csv(p, index=False)
    df = deposit_use(str(datadeposit(SURVEY, to=str(tmp_path / "base"), quiet=True)["path"]))
    new = deposit_apply(df, str(out))
    assert new.attrs["column_names_to_labels"]["q1"] == "Trust (local)"
    assert "zipcode" in new.columns and "month" not in new.columns


def test_missing_codes_follow_rows(tmp_path):
    from datadeposit import missing_codes
    datadeposit(SURVEY, to=str(tmp_path / "a"), quiet=True)
    d = deposit_use(str(tmp_path / "a"))
    assert missing_codes(d.q1).value_counts().to_dict() == {"": 463, ".d": 26, ".r": 11}
    want = missing_codes(d.q1)[d.wave == 1].value_counts().to_dict()
    for sub in (d[d.wave == 1].reset_index(drop=True), d[d.wave == 1].sort_values("income"),
                d[d.wave == 1][["id", "q1"]].merge(d[["id", "income"]], on="id")):
        r = datadeposit(sub, to=str(tmp_path / "b"), replace=True, quiet=True)
        assert r["verified"] == "passed"
        assert missing_codes(deposit_use(str(tmp_path / "b")).q1).value_counts().to_dict() == want


def test_nullable_types_and_awkward_columns(tmp_path, capsys):
    import datetime
    df = pd.DataFrame({
        "b": pd.array([True, None, False], dtype="boolean"), "i": pd.array([1, None, 3], dtype="Int64"),
        "d": [datetime.date(2020, 1, 2), None, datetime.date(1950, 5, 6)],
        "x": [1.5, np.inf, np.nan], "big": np.array([9007199254740993, 1, 2], dtype="int64"),
        "tz": pd.to_datetime(["2025-01-01 12:00"] * 3).tz_localize("America/Chicago"),
        "nested": [[1, 2], {"a": 1}, None], "_dta": [1, 2, 3], "in": [1, 2, 3]})
    r = datadeposit(df, to=str(tmp_path / "q"), name="q")
    out = capsys.readouterr().out
    assert r["verified"] == "passed"
    for word in ("infinite", "2^53", "UTC", "stored as text"):
        assert word in out
    back = deposit_use(str(tmp_path / "q"))
    assert back["big"].iloc[0] == "9007199254740993" and list(back.columns) == list(df.columns)


def test_unusable_targets_and_inputs(tmp_path):
    df = pd.DataFrame({"a": [1]})
    f = tmp_path / "afile.txt"
    f.write_text("x")
    with pytest.raises(DepositError, match="is a file"):
        datadeposit(df, to=str(f), replace=True, quiet=True)
    ro = tmp_path / "ro"
    ro.mkdir()
    ro.chmod(0o555)
    try:
        if not os.access(str(ro), os.W_OK):
            with pytest.raises(DepositError, match="cannot write"):
                datadeposit(df, to=str(ro / "x"), quiet=True)
    finally:
        ro.chmod(0o755)
    with pytest.raises(DepositError, match="unique"):
        datadeposit(pd.DataFrame([[1, 2]], columns=["a", "a"]), to=str(tmp_path / "d"), quiet=True)
    with pytest.raises(DepositError, match="not found"):
        datadeposit("no_such_file.dta", to=str(tmp_path / "n"), quiet=True)
    with pytest.raises(DepositError, match="not a datadeposit folder"):
        deposit_use(str(tmp_path))


def test_wide_file_is_fast(tmp_path):
    import time
    k = 1500
    df = pd.DataFrame({"q%d" % j: np.arange(50) % 5 + 1 for j in range(k)})
    df.attrs["column_names_to_labels"] = {"q%d" % j: "Question %d" % j for j in range(k)}
    t = time.time()
    r = datadeposit(df, to=str(tmp_path / "w"), name="wide", formats=["csv", "dta"], quiet=True)
    assert r["verified"] == "passed"
    assert time.time() - t < 120
    d = deposit_use(str(tmp_path / "w"))
    t = time.time()
    _ = [d[c].sum() for c in d.columns[:300]]
    assert time.time() - t < 5      # metadata is shared, not copied, on each column access


def test_default_folder_is_the_working_directory(tmp_path, monkeypatch):
    import shutil
    src = tmp_path / "02_cleaned"
    src.mkdir()
    shutil.copy(str(FIX / "auto.dta"), str(src / "mini.dta"))
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    r = datadeposit(str(src / "mini.dta"), quiet=True)
    assert os.path.samefile(os.path.dirname(r["path"]), str(work))
    assert not (src / "mini_deposit").exists()
    d = deposit_use(r["path"])
    r2 = datadeposit(d, quiet=True)
    assert r2["path"].endswith("mini_deposit_v2") and os.path.samefile(os.path.dirname(r2["path"]), str(work))


def test_text_to_number_is_exact_on_every_pandas(tmp_path):
    # columns with extended missing codes are read as text, then converted;
    # pandas before version 3 converted text with a parser that could miss the last digit
    rng = np.random.default_rng(7)
    vals = rng.uniform(-1, 1, 5000) * 10.0 ** rng.integers(-12, 15, 5000)
    from datadeposit import core, sources as src
    col = core.Column("x", "x", "double", "%10.0g", "", "", vals.copy(),
                      np.where(np.arange(5000) < 20, 1, 0).astype(np.int8))
    col.values[:20] = np.nan
    t = core.Table("exact", [col], 5000)
    from datadeposit import api
    back = api.to_frame(t)
    got = back["x"].to_numpy(dtype=float)
    assert np.array_equal(got[20:], vals[20:])
    p = tmp_path / "t.csv"
    p.write_text("x,flag\n" + "\n".join("%.17g,a" % v for v in vals) + "\n")
    t2 = src.read_any(str(p))
    assert np.array_equal(np.asarray(t2.columns[0].values, float), vals)


def test_long_whole_numbers_in_text_files_stay_text(tmp_path, capsys):
    f = tmp_path / "ids.csv"
    f.write_text("id,past,card,limit,sci,mixed\n"
                 "1234567890123456789,9007199254740993,4111111111111111,9007199254740992,1e20,1.5\n"
                 "1234567890123456790,12,-4111111111111112,-9007199254740992,2,123456789012345678\n")
    r = datadeposit(str(f), to=str(tmp_path / "d"))
    assert r["verified"] == "passed"
    assert "id, past kept as text because whole numbers beyond 2^53" in capsys.readouterr().out
    d = deposit_use(str(tmp_path / "d"))
    assert list(d.id) == ["1234567890123456789", "1234567890123456790"]
    assert list(d.past) == ["9007199254740993", "12"]
    assert [int(v) for v in d.card] == [4111111111111111, -4111111111111112]
    assert all(d[c].dtype == float for c in ("limit", "sci", "mixed"))


def test_folder_mode_skips_files_python_cannot_read(tmp_path, capsys):
    import gzip
    src = tmp_path / "in"
    src.mkdir()
    (src / "good.csv").write_text("a,b\n1,2\n")
    (src / "table.csv.gz").write_bytes(gzip.compress(b"a,b\n1,2\n"))
    (src / "model.rds").write_bytes(gzip.compress(b"X\n"))
    (src / "t.parquet").write_bytes(b"PAR1" + b"\x00" * 40)
    (src / "notes.gz").write_bytes(gzip.compress(b"Only prose here.\nNo table.\n"))
    r = datadeposit(folder=str(src), pattern="*", to=str(tmp_path / "d"))
    out = capsys.readouterr().out
    assert r["datasets"] == ["good", "table"] and r["verified"] == "passed"
    assert "skipped model.rds (the file is an R data file; deposit it from R" in out
    assert "skipped t.parquet (" in out and "skipped notes.gz (the file is compressed" in out
    with pytest.raises(DepositError, match="skipped: model.rds"):
        datadeposit(folder=str(src), pattern="*.rds", to=str(tmp_path / "e"))
    with pytest.raises(DepositError, match="R data file"):
        datadeposit(str(src / "model.rds"), to=str(tmp_path / "e"))


def test_formats_list_only_what_was_written(tmp_path, capsys):
    r = datadeposit(SURVEY, to=str(tmp_path / "n"), rscript="none")
    assert r["formats"] == ["csv", "dta"]
    out = capsys.readouterr().out
    assert "data formats: csv dta\n" in out and "no .rds was written" in out


def test_replace_never_deletes_a_source_file(tmp_path):
    d, q = tmp_path / "d", tmp_path / "q.txt"
    q.write_text("questions")
    datadeposit(SURVEY, to=str(d), rscript="none", include=str(q))
    manifest = (d / "MANIFEST.json").read_bytes()
    for bad, msg in ((str(tmp_path / "none.txt"), "not found"), (str(d / "docs" / "q.txt"), "would delete it"),
                     ([str(q), str(q)], "two include files")):
        with pytest.raises(DepositError, match=msg):
            datadeposit(SURVEY, to=str(d), rscript="none", include=bad, replace=True)
    inside = next((d / "data").glob("*.dta"))
    with pytest.raises(DepositError, match="would delete it"):
        datadeposit(str(inside), to=str(d), rscript="none", replace=True)
    assert (d / "MANIFEST.json").read_bytes() == manifest and (d / "docs" / "q.txt").exists() and inside.exists()
    datadeposit(SURVEY, to=str(d), rscript="none", include=str(q), replace=True)


def test_replace_keeps_the_users_files_and_one_column_keeps_its_rows(tmp_path):
    d = tmp_path / "dep"
    df = pd.DataFrame({"x": [1.5, None, 3.0]})
    datadeposit(df, to=str(d), name="x", rscript="none")
    mine = [d / "docs" / "note.txt", d / "data" / "mine.csv"]
    mine[0].parent.mkdir(exist_ok=True)
    for p in mine:
        p.write_text("mine")
    for _ in range(3):
        datadeposit(df, to=str(d), name="x", rscript="none", replace=True)
    assert all(p.read_text() == "mine" for p in mine)
    with pytest.raises(DepositError):
        datadeposit(df, to=str(d), name="mine", rscript="none", replace=True)
    assert all(p.read_text() == "mine" for p in mine)
    assert (d / "data" / "x.csv").read_text() == 'x\n1.5\n""\n3\n'


def test_numbers_codes_and_storage_types_keep_their_values(tmp_path):
    (tmp_path / "eu.csv").write_text("amt;n\n1,5;1.234\n2,25;5.678\n")
    (tmp_path / "us.csv").write_text("pop;v\n65,639;1.25\n46,281;2.5\n")
    d = tmp_path / "num"
    datadeposit([str(tmp_path / "eu.csv"), str(tmp_path / "us.csv")], to=str(d), rscript="none", quiet=True)
    eu, us = deposit_use(str(d), "eu"), deposit_use(str(d), "us")
    assert eu["amt"].tolist() == [1.5, 2.25] and eu["n"].tolist() == ["1.234", "5.678"]
    assert us["pop"].tolist() == ["65,639", "46,281"] and us["v"].tolist() == [1.25, 2.5]
    df = pd.DataFrame({"x": [1.5, 3.25]})
    cb = tmp_path / "cb"
    datadeposit(df, to=str(cb), name="x", nodata=True, quiet=True)
    p = cb / "metadata" / "x_variables.csv"
    p.write_text(p.read_text().replace('"double"', '"byte"'))
    assert deposit_apply(df, str(cb), types=True)["x"].tolist() == [1.5, 3.25]


def test_empty_datetimes_large_numbers_and_binary_data(tmp_path):
    d = str(tmp_path / "dt")
    df = pd.DataFrame({"t": pd.to_datetime([None, None]), "x": [1e200, 3e200]})
    assert datadeposit(df, to=d, name="x", rscript="none", quiet=True)["verified"] == "passed"
    with pytest.raises(DepositError):
        datadeposit(pd.DataFrame({"b": ["a\0b"]}), to=d, rscript="none", replace=True, quiet=True)
    assert deposit_verify(d, quiet=True)["ok"]
