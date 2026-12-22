from pathlib import Path
import math, json, zipfile, io, csv, sys, collections, hashlib
from xml.etree import ElementTree as ET
import ezdxf
from openpyxl import load_workbook
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from table_views import clothoid_table_rows
import clotoida_engine as engine

NS="{http://www.w3.org/2000/svg}"
def close(a,b,abs_tol=1e-10):
    if isinstance(a,(int,float)) and isinstance(b,(int,float)) and not isinstance(a,bool) and not isinstance(b,bool):
        return math.isclose(a,b,rel_tol=1e-12,abs_tol=abs_tol) and math.isfinite(a) and math.isfinite(b)
    return type(a)==type(b) and a==b

def eq(a,b,path="$"):
    if isinstance(a,dict):
        assert isinstance(b,dict) and a.keys()==b.keys(), path
        for k in a: eq(a[k],b[k],f"{path}.{k}")
    elif isinstance(a,(list,tuple)):
        assert isinstance(b,(list,tuple)) and len(a)==len(b),path
        for i,(x,y) in enumerate(zip(a,b)):eq(x,y,f"{path}[{i}]")
    else: assert close(a,b),f"{path}: {str(a)[:80]!r} != {str(b)[:80]!r}"

def xy(p):return (float(p[0]),float(p[1]))
def dist(a,b):return math.hypot(a[0]-b[0],a[1]-b[1])

def geometry(t):
    cl=t.get("clotoida",t.get("clotoida_intrare",[]))
    arc=t.get("arc_cerc",t.get("arc_central_Oi_0_0",[]))
    clpts=[(p["x_m"],p["y_m"]) for p in cl]
    arcpts=[(p["x_global_m"],p["y_global_m"]) if p["x_global_m"] is not None else
            (p["x_local_m"],p["y_local_m"]) for p in arc]
    pk=clpts+(arcpts[1:] if clpts and arcpts else arcpts)
    return cl,arc,clpts,arcpts,pk

def dxf_check(path,t,R):
    doc=ezdxf.read(io.StringIO(path.read_text(encoding="ascii")))
    assert doc.dxfversion=="AC1009"
    audit=doc.audit()
    assert not audit.errors,f"DXF audit errors {[(x.code,x.message) for x in audit.errors]}"
    msp=doc.modelspace()
    cl,arc,clpts,arcpts,pks=geometry(t)
    polys=[e for e in msp.query("POLYLINE") if e.dxf.layer=="CLOTOIDA"]
    arcs=[e for e in msp.query("ARC") if e.dxf.layer=="ARC_CERC"]
    assert len(polys)==bool(cl) and len(arcs)==bool(arc)
    if cl:
        pts=[xy(p) for p in polys[0].points()]
        assert len(pts)==81
        assert dist(pts[0],clpts[0])<2e-6 and dist(pts[-1],clpts[-1])<2e-6
        s_hi=cl[-1]["s_m"]
        A=math.sqrt(s_hi*cl[-1]["rho_m"])
        for i,pt in enumerate(pts):
            q=engine.punct_clotoida(s_hi*i/80,A)
            assert dist(pt,(q.x_m,q.y_m))<2e-6, f"clothoid vertex {i}"
    if arc:
        a=arcs[0]
        assert abs(a.dxf.radius-R)<1e-6
        assert abs((a.dxf.end_angle-a.dxf.start_angle)%360-arc[-1]["beta_g"]*.9)<2e-6
        tol=2e-6+R*math.radians(1e-6)
        assert dist(xy(a.start_point),arcpts[0])<tol and dist(xy(a.end_point),arcpts[-1])<tol
    centers=[xy(e.dxf.center) for e in msp.query("CIRCLE") if e.dxf.layer=="PICHETI"]
    assert all(min(dist(pk,center) for center in centers)<2e-6 for pk in pks)
    assert len([e for e in msp.query("TEXT") if e.dxf.layer=="TABEL_TEXT"])>0
    assert len([e for e in msp.query("LINE") if e.dxf.layer=="TABEL_LINII"])>0
    return {"entities":len(msp),"types":dict(collections.Counter(e.dxftype() for e in msp)),
            "audit_fixes":[str(x.message) for x in audit.fixes], "pickets":len(pks)}

def svg_check(path,t):
    root=ET.parse(path).getroot()
    assert root.tag==NS+"svg"
    view=list(map(float,root.attrib["viewBox"].split()));assert view[2]>0 and view[3]>0
    cl,arc,clpts,arcpts,pks=geometry(t)
    markers=[(float(c.attrib['cx']),float(c.attrib['cy'])) for c in root.iter(NS+"circle")
             if c.attrib.get("stroke-width")=="1.3" and c.attrib.get("r") in ("3.2","2.5")]
    assert len(markers)==len(pks),f"SVG marker count {len(markers)} vs {len(pks)}"
    # Fit the single isotropic mapping between engineering coordinates and SVG marker centres.
    # Select most distant point to minimize the effect of 0.01 px serialization.
    i=max(range(len(pks)),key=lambda i:dist(pks[0],pks[i]))
    s=dist(markers[0],markers[i])/dist(pks[0],pks[i])
    assert s>0
    px0,py0=markers[0];x0,y0=pks[0]
    transform=lambda q:(px0+(q[0]-x0)*s,py0-(q[1]-y0)*s)
    marker_err=max(dist(transform(q),p) for q,p in zip(pks,markers))
    assert marker_err<.03,marker_err
    curves={x.attrib["stroke"]:[tuple(map(float,p.split(","))) for p in x.attrib["points"].split()]
            for x in root.iter(NS+"polyline") if x.attrib.get("stroke") in ("#dc2626","#1d4ed8")}
    assert set(curves)==({"#dc2626"} if cl and not arc else {"#1d4ed8"} if arc and not cl else {"#dc2626","#1d4ed8"})
    gaps={}
    endpoint_marker_errors={}
    for col,points in [("#dc2626",clpts),("#1d4ed8",arcpts)]:
        if points:
            curve=curves[col];assert len(curve)>=80
            assert all(math.isfinite(v) for p in curve for v in p)
            start_index = 0 if col == "#dc2626" or not clpts else len(clpts)-1
            end_index = len(clpts)-1 if col == "#dc2626" else len(markers)-1
            for label,idx,actual in [("start",start_index,curve[0]),("end",end_index,curve[-1])]:
                endpoint_marker_errors[f"{col}/{label}"] = dist(actual,markers[idx])
            for label,actual,expected in [("start",curve[0],transform(points[0])),("end",curve[-1],transform(points[-1]))]:
                drift=dist(actual,expected)
                if drift>.03: gaps[f"{col}/{label}"]={"pixels":drift,"meters":drift/s}
    return {"markers":len(markers),"marker_max_px":marker_err,"endpoint_gaps":gaps,"endpoint_marker_errors_px":endpoint_marker_errors}

def xlsx_check(path,t,meta,summary):
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        for name in z.namelist():
            if name.endswith((".xml",".rels")): ET.fromstring(z.read(name))
    wb=load_workbook(path,data_only=False)
    assert wb.sheetnames==["Trasare","Elemente_principale"]
    ws=wb["Trasare"]; assert ws.page_setup.orientation=="landscape"
    cl,arc,_,_,_=geometry(t)
    def row_matches(row,values):
        for j,v in enumerate(values,1):
            a=ws.cell(row,j).value
            assert close("∞" if v is None else v,a),f"{row},{j}: {v!r} != {a!r}"
    if cl:
        key="clotoida" if "clotoida" in t else "clotoida_intrare"
        m=meta[key]
        A,rows=clothoid_table_rows(cl,capat_label=m.get("capat_label","Hi"),origine_label=m.get("origine_label","Oi"))
        assert close(ws.cell(1,14).value,A)
        for i,row in enumerate(rows,4): row_matches(i,row)
    if arc:
        start=(4+len(cl)+1+3) if cl else 4
        keys=(["pichet","phi_g","r_m","x_local_m","y_local_m","x_global_m","y_global_m","phi_global_g","r_global_m","c_m"]
            if cl else ["pichet","phi_g","r_m","x_local_m","y_local_m","c_m"])
        for i,p in enumerate(arc,start): row_matches(i,[p[k] for k in keys])
    summary_ws=wb["Elemente_principale"]
    blocks=[
        ("geometrie_CLC","Geometrie racordare CLC"),
        ("geometrie_CC","Geometrie racordare CC (Clotoidă - Clotoidă)"),
        ("clotoida_reala","Clotoida reală"),
        ("clotoida_baza_A_1","Anexa I - Clotoida de bază (A = 1)"),
        ("rapoarte_anexa_II","Anexa II - Rapoarte independente de A")]
    selected=[(title,summary[k]) for k,title in blocks if isinstance(summary.get(k),dict)]
    expected=[]
    for title,block in selected or [("Elemente geometrice",summary)]:
        expected.append((title,None))
        for k,v in block.items():
            if isinstance(v,(dict,list)):continue
            expected.append((k,("Da" if v else "Nu") if isinstance(v,bool) else "-" if v is None else v))
    for i,(label,val) in enumerate(expected,2):
        assert summary_ws.cell(i,1).value==label, f"summary label {i}"
        assert close(summary_ws.cell(i,2).value,val), f"summary value {i}"
    assert summary_ws.max_row==len(expected)+1
    snapshot={}
    for s in wb:
        cells=[[{"v":c.value,"format":c.number_format,"style":c.style_id} for c in row] for row in s.iter_rows()]
        snapshot[s.title]={"dims":[s.max_row,s.max_column],"cells":cells,"merged":sorted(str(x) for x in s.merged_cells.ranges),
                           "column_widths":{k:v.width for k,v in s.column_dimensions.items()},
                           "row_heights":{str(k):v.height for k,v in s.row_dimensions.items()},
                           "freeze":s.freeze_panes,"orientation":s.page_setup.orientation,"paper_size":s.page_setup.paperSize}
    return snapshot

def zip_check(folder,t,summary):
    files={"detaliu_si_tabele_trasare.dxf":"dxf","tabele_trasare.xlsx":"xlsx","detaliu_trasare.svg":"svg"}
    with zipfile.ZipFile(folder/"export.zip") as z:
        assert z.testzip() is None
        assert set(z.namelist())==set(files)|{"raport_trasare.html","rezultate.json"}|{name+".csv" for name in t}
        for name,ext in files.items(): assert z.read(name)==(folder/f"export.{ext}").read_bytes()
        eq(json.loads(z.read("rezultate.json")),summary)
        html=z.read("raport_trasare.html").decode()
        assert (folder/"export.svg").read_text() in html
        assert "<table" in html
        for name,rows in t.items():
            raw=z.read(name+".csv").decode("utf-8-sig")
            reader=csv.DictReader(io.StringIO(raw)); actual=list(reader)
            assert len(actual)==len(rows)
            for e,a in zip(rows,actual):
                assert set(e)==set(a)
                for k,v in e.items():
                    if v is None: assert a[k]==""
                    elif isinstance(v,(float,int)) and not isinstance(v,bool): assert close(float(a[k]),v)
                    else: assert a[k]==str(v)
        return html,z.namelist()

def validate(folder,info):
    r=json.loads((folder/"result.json").read_text())
    t=r["tables"];met=r["meta"]
    report={}
    for name,fn in [("DXF",lambda:dxf_check(folder/"export.dxf",t,info["R"])),
                    ("SVG",lambda:svg_check(folder/"export.svg",t)),
                    ("XLSX",lambda:xlsx_check(folder/"export.xlsx",t,met,r["summary"])),
                    ("ZIP",lambda:zip_check(folder,t,r["summary"]))]:
        try:report[name]=fn()
        except Exception as e:report[name]={"error":f"{type(e).__name__}: {e}"}
    return r,report

def verify(ROOT):
    native=ROOT/"native";browser=ROOT/"browser"
    n=json.loads((native/"generation.json").read_text());b=json.loads((browser/"generation.json").read_text())
    assert n["sources"]==b["sources"] and n["cases"].keys()==b["cases"].keys()
    assert n["cases_sha256"]==b["cases_sha256"]
    assert len(n["cases"])==18 and not n["errors"] and not b["errors"]
    assert n["openpyxl"]==b["openpyxl"]=="3.1.5"
    out={"sources_identical":True,"native":n["python"],"browser":b["python"],"openpyxl":b["openpyxl"],
         "case_count":len(n["cases"]),"cases":{}}
    for name,info in n["cases"].items():
        f1,f2=native/name,browser/name
        r1,v1=validate(f1,info);r2,v2=validate(f2,info)
        row={"errors":{},"equivalence":{},"geometry":{}}
        try:eq(r1,r2);row["equivalence"]["result"]="PASS"
        except AssertionError as e:row["errors"]["result"]=str(e)
        for fmt in ("DXF","SVG","XLSX","ZIP"):
            for env,v in (("native",v1),("browser",v2)):
                if isinstance(v[fmt],dict) and "error" in v[fmt]:row["errors"][f"{env}/{fmt}"]=v[fmt]["error"]
            if fmt in ("DXF","SVG"):
                row["geometry"][fmt]={"native":v1[fmt],"browser":v2[fmt]}
                row["equivalence"][fmt+"_byte_equal"]=(f1/f"export.{fmt.lower()}").read_bytes()==(f2/f"export.{fmt.lower()}").read_bytes()
            elif fmt=="XLSX":
                try:eq(v1[fmt],v2[fmt]);row["equivalence"]["XLSX_semantic"]="PASS"
                except AssertionError as e:row["errors"]["XLSX_compare"]=str(e)
            else:
                if isinstance(v1[fmt],tuple) and isinstance(v2[fmt],tuple):
                    row["equivalence"]["ZIP_html_equal"]=v1[fmt][0]==v2[fmt][0]
                    row["equivalence"]["ZIP_member_list_equal"]=v1[fmt][1]==v2[fmt][1]
        out["cases"][name]=row
        print(name, row["errors"], row["equivalence"], "SVG gaps", v2["SVG"].get("endpoint_gaps") if isinstance(v2["SVG"],dict) else None)
    downloads=json.loads((browser/"downloads.json").read_text())
    assert len(downloads)==72 and all(x["status"]=="PASS" for x in downloads)
    assert {(d["case"],d["format"]) for d in downloads} == {(c,f) for c in n["cases"] for f in ("dxf","xlsx","svg","zip")}
    for d in downloads:
        case=browser/d["case"]
        payload=(case/f"export.{d['format']}").read_bytes()
        assert hashlib.sha256(payload).hexdigest()==d["sha256"]
        assert payload==(case/f"download.{d['format']}").read_bytes()
    errors=[]
    for name,row in out["cases"].items():
        if row["errors"]:
            errors.append(f"{name}: {row['errors']}")
        expected={"result":"PASS","DXF_byte_equal":True,"SVG_byte_equal":True,
                  "XLSX_semantic":"PASS","ZIP_html_equal":True,"ZIP_member_list_equal":True}
        if row["equivalence"] != expected:
            errors.append(f"{name}: cross-runtime mismatch")
        for env,data in row["geometry"]["SVG"].items():
            if data.get("endpoint_gaps") or any(v > .02 for v in data.get("endpoint_marker_errors_px",{}).values()):
                errors.append(f"{name}/{env}: SVG curve endpoint mismatch")
    out["status"]="FAIL" if errors else "PASS"
    out["errors"]=errors
    out["downloads"]=len(downloads)
    (ROOT/"verification.json").write_text(json.dumps(out,ensure_ascii=False,indent=2))
    print("M2 verdict:",out["status"],"cases",out["case_count"],"downloads",len(downloads),"errors",errors)
    if errors:
        raise SystemExit(1)
