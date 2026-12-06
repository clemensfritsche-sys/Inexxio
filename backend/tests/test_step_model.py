"""►►► **3D-Modell (STEP) – lesen, ohne zu raten.** ◄◄◄

Masse mit fester Kennung, Toleranz und Grafik; die Einheit steht am Wert (Geometrie in m,
Masse in mm – beides wird mm); die KI bekommt die Zusammenfassung, nie die rohe Datei.
"""

from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.auth import require_employee
from app.core.database import get_db
from app.domain import step
from app.domain.errors import Rejected
from app.routers import documents as router
from app.services import ai, documents as docs, reading
from tests.factories import new_person

# Eine kleine AP242-Datei wie aus Onshape: Geometrie in METER, Masse in MILLIMETER.
STEP = """ISO-10303-21;
HEADER;
FILE_NAME('Kopfplatte.step','',(''),(''),'','','');
ENDSEC;
DATA;
#1=PRODUCT('Kopfplatte','Kopfplatte','',(#2));
#2=PRODUCT_CONTEXT('',#3,'mechanical');
#10=(
GEOMETRIC_REPRESENTATION_CONTEXT(3)
GLOBAL_UNIT_ASSIGNED_CONTEXT((#11,#12))
REPRESENTATION_CONTEXT('Part 1','TOP_LEVEL_ASSEMBLY_PART')
);
#11=(
LENGTH_UNIT()
NAMED_UNIT(*)
SI_UNIT($,.METRE.)
);
#12=(
NAMED_UNIT(*)
PLANE_ANGLE_UNIT()
SI_UNIT($,.RADIAN.)
);
#20=(
LENGTH_UNIT()
NAMED_UNIT(*)
SI_UNIT(.MILLI.,.METRE.)
);
#30=SHAPE_ASPECT('AXIS_DISTANCE.A1',$,#99,.T.);
#31=SHAPE_ASPECT('AXIS_DISTANCE.A2',$,#99,.T.);
#32=DIMENSIONAL_LOCATION('linear distance centre','AXIS_DISTANCE.A1',#30,#31);
#33=(
LENGTH_MEASURE_WITH_UNIT()
MEASURE_REPRESENTATION_ITEM()
MEASURE_WITH_UNIT(POSITIVE_LENGTH_MEASURE(90.),#20)
REPRESENTATION_ITEM('nominal value')
);
#34=SHAPE_DIMENSION_REPRESENTATION('',(#33),#10);
#35=DIMENSIONAL_CHARACTERISTIC_REPRESENTATION(#32,#34);
#36=MEASURE_WITH_UNIT(LENGTH_MEASURE(-0.2),#20);
#37=MEASURE_WITH_UNIT(LENGTH_MEASURE(0.2),#20);
#38=TOLERANCE_VALUE(#36,#37);
#39=PLUS_MINUS_TOLERANCE(#38,#32);
#40=SHAPE_ASPECT('DIAMETER.D1',$,#99,.T.);
#41=DIMENSIONAL_SIZE(#40,'diameter');
#42=(
LENGTH_MEASURE_WITH_UNIT()
MEASURE_REPRESENTATION_ITEM()
MEASURE_WITH_UNIT(POSITIVE_LENGTH_MEASURE(18.),#20)
REPRESENTATION_ITEM('nominal value')
);
#43=SHAPE_DIMENSION_REPRESENTATION('',(#42),#10);
#44=DIMENSIONAL_CHARACTERISTIC_REPRESENTATION(#41,#43);
#50=COORDINATES_LIST('',3,((0.,0.,0.),(0.09,0.,0.),(0.09,0.01,0.)));
#51=TESSELLATED_CURVE_SET('',#50,((1,2,3)));
#52=COMPLEX_TRIANGULATED_SURFACE_SET('',#50,3,(),(),((1,2,3)),());
#53=TESSELLATED_GEOMETRIC_SET('',(#51,#52));
#54=TESSELLATED_ANNOTATION_OCCURRENCE('linear dimension',(#60),#53);
#55=DRAUGHTING_CALLOUT('linear dimension',(#54));
#56=DRAUGHTING_MODEL_ITEM_ASSOCIATION('','',#32,#58,#55);
#57=TESSELLATED_GEOMETRIC_SET('',(#51));
#59=TESSELLATED_ANNOTATION_OCCURRENCE('weld symbol',(#60),#57);
#61=DRAUGHTING_CALLOUT('weld symbol',(#59));
ENDSEC;
END-ISO-10303-21;
"""


def test_dimensions_carry_their_cad_id_kind_value_and_tolerance():
    m = step.parse(STEP)
    assert m.product == "Kopfplatte"
    by = {d.id: d for d in m.dims}
    assert set(by) == {"AXIS_DISTANCE.A1", "DIAMETER.D1"}
    a = by["AXIS_DISTANCE.A1"]
    assert (a.kind, a.value, a.lo, a.hi) == ("Achsabstand", 90.0, -0.2, 0.2)
    assert step.label(a) == "Achsabstand 90 ±0.2 mm"
    assert step.label(by["DIAMETER.D1"]) == "Durchmesser Ø18 mm"


def test_units_are_read_never_guessed():
    """Fehlerform: die Einheit der Geometrie (m) auf das Mass anwenden → 90'000."""
    m = step.parse(STEP)
    a = next(d for d in m.dims if d.id == "AXIS_DISTANCE.A1")
    # Grafik in m → mm: der zweite Punkt liegt bei 90 mm, nicht bei 0.09
    assert a.lines[:6] == [0.0, 0.0, 0.0, 90.0, 0.0, 0.0]
    assert len(a.tris) == 9
    inch = STEP.replace("SI_UNIT(.MILLI.,.METRE.)", "CONVERSION_BASED_UNIT('INCH',#21)")
    assert next(d for d in step.parse(inch).dims if d.id == "DIAMETER.D1").value == 18 * 25.4


def test_graphics_without_a_dimension_stand_alone():
    m = step.parse(STEP)
    assert [d.kind for d in m.marks] == ["Schweisssymbol"]
    assert not next(d for d in m.dims if d.id == "DIAMETER.D1").lines


def test_a_step_without_pmi_is_no_error():
    m = step.parse("ISO-10303-21;\nDATA;\n#1=PRODUCT('Welle','Welle','',(#2));\nENDSEC;\n")
    assert m.product == "Welle" and m.dims == [] and "keine" in step.summary(m)


def test_umlauts_as_step_writes_them_come_back_as_letters():
    # Onshape schreibt «ü» als \X2\00FC\X0\ (ISO 10303-21) – nie roh in den Namen
    raw = "ISO-10303-21;\nDATA;\n#1=PRODUCT('B\\X2\\00FC\\X0\\gel K\\X\\E4se','x','',(#2));\nENDSEC;\n"
    assert step.parse(raw).product == "Bügel Käse"


def test_the_file_is_known_by_its_first_bytes():
    assert docs.sniff(STEP.encode(), "") == step.MIME
    assert docs.sniff(STEP.encode(), "application/octet-stream") == step.MIME
    assert docs.sniff(b"%PDF-1.4", "") == "application/pdf"


def test_the_ai_reads_the_summary_never_the_raw_file(db, monkeypatch):
    seen = {}

    def ask(db, **kw):
        seen["content"] = kw["content"][0]
        return None
    monkeypatch.setattr(ai, "ask", ask)
    reading.propose(db, raw=STEP.encode(), mime=step.MIME, actor=new_person(db, "employee"))
    text = seen["content"]["text"]
    assert "Achsabstand 90 ±0.2 mm" in text and "Durchmesser Ø18 mm" in text
    assert "ISO-10303" not in text and "COORDINATES_LIST" not in text


@pytest.fixture
def client(db):
    db.commit = db.flush
    staff = new_person(db, "employee")
    app = FastAPI()
    app.include_router(router.router)
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[require_employee] = lambda: staff
    return SimpleNamespace(db=db, staff=staff, http=TestClient(app))


def test_the_viewer_gets_the_model_of_a_draft_and_of_a_document(client):
    r = client.http.post("/api/v1/erp/documents/model",
                         files={"files": ("k.step", STEP.encode(), "application/octet-stream")})
    assert r.status_code == 200, r.text
    assert {d["label"] for d in r.json()["dims"]} == {"Achsabstand 90 ±0.2 mm", "Durchmesser Ø18 mm"}
    doc, _ = docs.file(client.db, raw=STEP.encode(), filename="k.step", mime="", art="3D-Modell",
                       name="Kopfplatte", source="file", refs=[], actor=client.staff)
    assert doc.mime == step.MIME
    r = client.http.get(f"/api/v1/erp/documents/{doc.object_id}/model")
    assert r.status_code == 200 and r.json()["product"] == "Kopfplatte"
    pdf, _ = docs.file(client.db, raw=b"%PDF-1.4 x", filename="a.pdf", mime="application/pdf",
                       art="Zeichnung", name="X", source="file", refs=[], actor=client.staff)
    with pytest.raises(Rejected, match="kein 3D-Modell"):
        client.http.get(f"/api/v1/erp/documents/{pdf.object_id}/model")


# ─── Etappe 2: ein Mass aus dem Modell als Prüfpunkt ───────────────────────────

from app.domain import capture_types, modules  # noqa: E402
from app.services import workstep  # noqa: E402

MEASURE = capture_types.get("measure")


def _point(**kw):
    base = {"label": "Achsabstand 90", "type": "measure", "target": 90, "tolerance": 0.2, "unit": "mm"}
    base.update(kw)
    return base


def test_a_tolerance_can_differ_downwards():
    p = MEASURE.clean(_point(target=18, tolerance=0.1, below=0.05))
    assert p["below"] == 0.05
    assert MEASURE.verdict(p, 18.1) and MEASURE.verdict(p, 17.95)
    # Fehlerform: «below» überlesen → 17.92 ginge als ±0.1 durch
    assert not MEASURE.verdict(p, 17.92) and not MEASURE.verdict(p, 18.11)
    # gleich wie oben → nicht gespeichert (keine zweite Schreibweise für ±)
    assert "below" not in MEASURE.clean(_point(below=0.2))
    with pytest.raises(Rejected):
        MEASURE.clean(_point(below=-1))


def test_iso_2768_m_steps():
    assert [step.general_tolerance(v) for v in (6, 6.1, 30, 90, 154, 400, 1000, 2000, 5000)] == \
        [0.1, 0.2, 0.2, 0.3, 0.5, 0.5, 0.8, 1.2, 2.0]


def test_the_model_reference_has_its_form():
    p = MEASURE.clean(_point(model={"document": 100_000_001, "dim": "AXIS_DISTANCE.A1"}))
    assert p["model"] == {"document": 100_000_001, "dim": "AXIS_DISTANCE.A1"}
    for bad in ({"document": "x", "dim": "A"}, {"document": 1, "dim": ""}, "A1"):
        with pytest.raises(Rejected):
            MEASURE.clean(_point(model=bad))


def _step(points, documents):
    return {"module_type": "datenerfassung",
            "config": modules.get("datenerfassung").clean_step(
                {"points": points, "documents": documents})}


def test_the_model_must_be_a_document_of_the_step_and_hold_the_dimension(db):
    staff = new_person(db, "employee")
    doc, _ = docs.file(db, raw=STEP.encode(), filename="k.step", mime="", art="3D-Modell",
                       name="Kopfplatte", source="file", refs=[], actor=staff)
    ok = _point(model={"document": doc.object_id, "dim": "AXIS_DISTANCE.A1"})
    assert workstep.problems(db, [_step([ok], [doc.object_id])]) == []
    # Fehlerform 1: das Modell hängt nicht am Schritt → keine Referenz mit Schloss
    loose = workstep.problems(db, [_step([ok], [])])
    assert len(loose) == 1 and "keine Unterlage dieses Schritts" in loose[0]
    # Fehlerform 2: ein Mass, das es im Modell nicht gibt
    gone = _point(model={"document": doc.object_id, "dim": "DISTANCE.NIX"})
    assert "gibt es im Modell" in workstep.problems(db, [_step([gone], [doc.object_id])])[0]
