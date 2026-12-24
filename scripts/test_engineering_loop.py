import contextlib
from copy import deepcopy
from types import SimpleNamespace
from dataclasses import replace
import io
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

import engineering_cases as cases
import engineering_loop as engine


class TestLoop(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.run_dir = self.folder/"trial"

    def invoke(self,*options):
        args = ["engineering_loop.py", *map(str,options)]
        with patch.object(sys,"argv",args), contextlib.redirect_stdout(io.StringIO()):
            return engine.cli()

    def results(self):
        return cases.load(self.run_dir/"status.json")["cases"]

    def payload(self,case):
        return self.run_dir/self.results()[case]["folder"]/"payload"

    def test_plan(self):
        self.assertEqual(engine.plan(["preview","impact","preview"]),["inventory","cad","preview","impact"])
        with self.assertRaisesRegex(ValueError,"stop target absent"):
            self.invoke("--only","drive","--stop-after","cad","--out",self.run_dir)
        self.assertFalse(self.run_dir.exists())
        with patch.dict(engine.CASES,{"inventory":replace(engine.CASES["inventory"],parents=("preview",))}):
            with self.assertRaisesRegex(ValueError,"Invalid dependency: preview"):
                engine.plan(["preview"])

    def test_repeated_resume(self):
        self.assertEqual(self.invoke("--only","drive","terrain","--out",self.run_dir,"--stop-after","drive"),3)
        self.assertEqual(set(self.results()),{"drive"})
        old = self.results()["drive"]["id"]
        self.assertEqual(self.invoke("--resume",self.run_dir),0)
        self.assertTrue(self.results()["drive"]["reused"])
        self.assertFalse(self.results()["terrain"]["reused"])
        self.assertEqual(old,self.results()["drive"]["id"])
        with self.assertRaises(FileExistsError):
            self.invoke("--only","terrain","--out",self.run_dir)
        self.assertEqual(self.invoke("--resume",self.run_dir),0)
        self.assertTrue(all(r["reused"] for r in self.results().values()))
        data = cases.load(self.run_dir/"run.json")
        data["items"].reverse()
        engine.write(self.run_dir/"run.json",data)
        with self.assertRaisesRegex(ValueError,"run graph changed"):
            self.invoke("--resume",self.run_dir)

    def test_corrupt_output_and_receipt(self):
        self.assertEqual(self.invoke("--only","impact","drive","--out",self.run_dir),0)
        items = self.results()
        origin = self.payload("inventory")
        file = origin/"values.json"
        value = cases.load(file)
        value["measured"]["parts"] -= 1
        engine.write(file,value)
        self.assertEqual(self.invoke("--resume",self.run_dir),0)
        for name in ("inventory","impact"):
            self.assertNotEqual(self.results()[name]["id"],items[name]["id"])
        self.assertTrue(self.results()["drive"]["reused"])
        self.assertEqual(cases.load(file),value)
        self.assertEqual(cases.load(self.payload("inventory")/"values.json")["measured"]["parts"],value["measured"]["parts"]+1)
        receipt = self.payload("impact").parent/"record.json"
        d = cases.load(receipt)
        d["result"]["measured"]["drop_m"] = .50
        engine.write(receipt,d)
        self.assertEqual(self.invoke("--resume",self.run_dir),0)
        self.assertTrue(self.results()["inventory"]["reused"])
        self.assertFalse(self.results()["impact"]["reused"])
        self.assertEqual(cases.load(self.payload("impact")/"values.json")["measured"]["drop_m"],.25)
        self.assertEqual(len(list((self.run_dir/"attempts").glob("impact-*"))),3)

    def test_real_injected_part(self):
        bad = cases.manifest()
        bad["parts"][-1]["id"]=bad["parts"][0]["id"]
        with patch.object(cases,"manifest",return_value=bad):
            self.assertEqual(self.invoke("--only","impact","drive","--out",self.run_dir),1)
        self.assertEqual(self.results()["inventory"]["state"],"rejected")
        self.assertIn("duplicate part",self.results()["inventory"]["reason"])
        self.assertEqual(self.results()["impact"]["state"],"blocked")
        self.assertEqual(self.results()["drive"]["state"],"verified")
        self.assertEqual(self.invoke("--resume",self.run_dir),0)
        self.assertTrue(self.results()["drive"]["reused"])
        self.assertFalse(self.results()["impact"]["reused"])

    def test_frozen_input_and_missing_dependency(self):
        data = self.folder/"copy"
        data.mkdir()
        for name in ("snapshot.json","geometry.npz"):
            shutil.copyfile(cases.DATA/name,data/name)
        file = data/"geometry.npz"
        value = file.read_bytes()
        with patch.object(cases,"DATA",data):
            file.write_bytes(value[:543]+bytes([value[543]^1])+value[544:])
            self.assertNotEqual(cases.sha(file),cases.load(data/"snapshot.json")["files"][file.name])
            self.assertEqual(self.invoke("--only","drive","--out",self.run_dir),1)
            self.assertIn("input changed: geometry.npz",self.results()["drive"]["reason"])
            file.write_bytes(value)
            self.assertEqual(self.invoke("--resume",self.run_dir),0)
        with patch.dict(engine.CASES,{"drive":replace(engine.CASES["drive"],inputs=("reference/engineering/not-installed.invalid",))}):
            self.assertEqual(self.invoke("--resume",self.run_dir),2)
            self.assertEqual(self.results()["drive"]["state"],"unavailable")
        with patch.dict(engine.CASES,{"drive":replace(engine.CASES["drive"],sources=("missing_script",))}):
            self.assertEqual(self.invoke("--resume",self.run_dir),2)
            self.assertIn("missing_script",self.results()["drive"]["reason"])

    def test_missing_engine(self):
        with patch.object(cases,"binary",side_effect=FileNotFoundError("FreeCAD python")):
            self.assertEqual(self.invoke("--only","preview","--out",self.run_dir),2)
        self.assertEqual(self.results()["cad"]["state"],"unavailable")
        self.assertEqual(self.results()["preview"]["state"],"blocked")
        self.assertEqual(self.results()["inventory"]["state"],"verified")

    def test_result_integrity(self):
        with patch.object(cases,"drive",return_value=dict(measured=dict(teeth=105),scope="belt",negative={})):
            self.assertEqual(self.invoke("--only","drive","--out",self.run_dir),1)
        self.assertIn("incomplete result",self.results()["drive"]["reason"])
        with patch.object(cases,"drive",side_effect=RuntimeError("solver exited")):
            self.assertEqual(self.invoke("--resume",self.run_dir),2)
        self.assertEqual(self.results()["drive"]["state"],"error")
        self.assertIn("solver exited",self.results()["drive"]["reason"])
        self.assertEqual(self.invoke("--resume",self.run_dir),0)
        self.assertFalse(self.results()["drive"]["reused"])

    def test_input_changed_in_flight(self):
        original = cases.drive
        def changed(work):
            out = original(work)
            engine.CASES["drive"] = replace(engine.CASES["drive"],inputs=engine.fixture("geometry.npz","supports.json"))
            return out
        with patch.dict(engine.CASES,{}),patch.object(cases,"drive",changed):
            self.assertEqual(self.invoke("--only","drive","--out",self.run_dir),1)
        self.assertIn("input changed during execution",self.results()["drive"]["reason"])
        self.assertEqual(self.invoke("--resume",self.run_dir),0)
        self.assertFalse(self.results()["drive"]["reused"])

    def test_source_revision(self):
        stock = cases.load
        snapshot = cases.DATA/"snapshot.json"
        def other(path):
            data = stock(path)
            if path==snapshot:
                sources=data["sources"]
                key=engine.MODEL+"parts_manifest.json"
                sources[key]=sources["web/assets/models/checks/board_register.json"]
                self.assertNotEqual(sources[key],cases.sha(engine.ROOT/key))
            return data
        with patch.object(cases,"load",other):
            self.assertEqual(self.invoke("--only","impact","terrain","--out",self.run_dir),1)
        self.assertIn("snapshot source changed: web/assets/models/parts_manifest.json",self.results()["impact"]["reason"])
        self.assertEqual(self.results()["terrain"]["state"],"verified")
        self.assertEqual(self.invoke("--resume",self.run_dir),0)
        self.assertTrue(self.results()["terrain"]["reused"])
        self.assertTrue(self.results()["inventory"]["reused"])

    def test_libre_clearance_symmetry(self):
        from compare_engineering_runs import comparable
        def libre_messages(rows):
            control = {"erc":{},"open":{},"clearance":{"drc":rows}}
            return comparable("jf_librepcb",{"negative":control})["negative"]["clearance"]["drc"]
        a = "Clearance on 'Top Copper': 'T13' trace ↔ 'T14' trace < 0.15 mm"
        b = "Clearance on 'Top Copper': 'T14' trace ↔ 'T13' trace < 0.15 mm"
        c = "Clearance on 'Top Copper': 'T14' trace ↔ 'J1:13' < 0.15 mm"
        self.assertEqual(libre_messages([a,c]),libre_messages([c,b]))
        for changed in (b.replace("0.15","0.16"),b.replace("T13","T15"),b.replace("Top","Bottom")):
            self.assertNotEqual(changed,b)
            self.assertNotEqual(libre_messages([a,c]),libre_messages([c,changed]))
        self.assertNotEqual(libre_messages([a,c]),libre_messages([c,b,b]))
        self.assertNotEqual(libre_messages(["J1 → J2"]),libre_messages(["J2 → J1"]))

    def test_three_board_graph(self):
        expect = ["head_review","head_routing","head_signal","head_fit"]
        self.assertEqual(engine.plan(["head_fit"]),expect)
        self.assertEqual(engine.SUITES["head"],expect)
        self.assertEqual(engine.SUITES["eda"],["jf_kicad","jf_librepcb"])
        self.assertEqual(set(engine.SUITES["bench"]),set(engine.CASES)-{"release"})
        with patch.object(cases,"binary",side_effect=FileNotFoundError("KiCad absent")):
            self.assertEqual(self.invoke("--only","head_fit","drive","--out",self.run_dir),2)
        items = self.results()
        self.assertEqual(items["head_review"]["state"],"unavailable")
        self.assertIn("KiCad absent",items["head_review"]["reason"])
        self.assertEqual([items[k]["state"] for k in expect[1:]],["blocked"]*3)
        self.assertEqual(items["drive"]["state"],"verified")
        with self.assertRaises(SystemExit) as error, contextlib.redirect_stderr(io.StringIO()):
            self.invoke("--resume",self.run_dir,"--expect-suite","core")
        self.assertEqual(error.exception.code,2)
        self.assertEqual(self.results(),items)

    def test_installed_pin_order(self):
        with patch.object(sys,"path",[str(engine.ROOT/"scripts/eda"),*sys.path]):
            import head_fit
        data = cases.load(engine.ROOT/engine.COMPUTE/"head-fit/fit.json")
        pairs = data["pairs"]
        tips = {"PCB_CPU_JI_Fingers":[p["CPU"] for p in pairs],"PCB_ISP_JX_Fingers":[p["ISP"] for p in pairs]}
        native = dict(contacts=tips,bridge=data["bridge"])
        self.assertEqual(len(pairs),28)
        self.assertEqual(head_fit.contacts(data["cards"],native),pairs)
        for i in range(len(pairs)):
            cards = deepcopy(data["cards"])
            pins = cards["ISP"]["connectors"]["JX"]["pads"]
            a,b = pins[i],pins[(i+1)%len(pins)]
            a["pin"],b["pin"] = b["pin"],a["pin"]
            self.assertNotEqual(cards,data["cards"])
            with self.assertRaisesRegex(ValueError,"crossed contacts"):
                head_fit.contacts(cards,native)
        check = head_fit.paths(pairs)
        self.assertEqual(check,data["paths"])
        self.assertEqual(check["original"]+check["new"]+len(check["aliases"]),check["rows"])
        self.assertEqual(check["unique"],check["rows"]-len(check["aliases"]))

    def test_head_witness(self):
        study = cases.load(engine.ROOT/engine.COMPUTE/"head-fit/fit.json")
        with patch.object(cases,"head_trial",return_value=study):
            self.assertEqual(cases.head_fit(self.folder)["measured"]["paths"],study["paths"]["unique"])
            fault = next(q for q in study["negatives"] if q["fault"]=="straight pin numbering")
            fault["reason"]="solver crashed"
            with self.assertRaisesRegex(cases.Rejected,"no wrong pin"):
                cases.head_fit(self.folder)

    def test_native_board_equivalence(self):
        import sexpdata
        with patch.object(sys, "path", [str(engine.ROOT/"scripts/eda"), *sys.path]):
            from head_rebuild import REVIEW, project
            from head_routing import stable_board
            from head_check import group, one
        path = project(REVIEW, "CPU")
        source = sexpdata.loads(path.read_text("utf8"))
        poly, = [q for fp in group(source, "footprint") for q in group(fp, "fp_poly")]
        ref = one(poly, "uuid")
        point = group(one(poly, "pts"), "xy")[0]
        sample = self.folder/"single.kicad_pcb"
        def capture():
            sample.write_text(sexpdata.dumps(source), encoding="utf8")
            return stable_board(sample)
        original = stable_board(path)
        ref[1] = "8042f7c4-0816-419d-945d-24ff8b7e097d"
        self.assertEqual(capture(), original)
        point[1] += .01
        self.assertNotEqual(capture(), original)
        ref[1] = one(group(source, "footprint")[0], "uuid")[1]
        with self.assertRaisesRegex(ValueError, "referenced child id"):
            capture()

    def test_rebuild_recovery(self):
        with patch.object(sys, "path", [str(engine.ROOT/"scripts/eda"), *sys.path]):
            import head_rebuild as rebuild
        work = self.folder / "work"
        cpu = work / "CPU"
        retry = cpu / "readback.xml-repeat"
        retry.mkdir(parents=True)
        name = "readback.xml"
        event = cpu / (name + ".exit.json")
        args = ["sch", "export", "netlist", "--format", "kicadxml", "-o", name, "CPU.kicad_sch"]
        row = {"args": args, "exit": 0xC0000409}
        rebuild.dump(event, row)
        with self.assertRaisesRegex(ValueError, "process history drift"):
            rebuild.process_history(work, [])
        with self.assertRaisesRegex(ValueError, "missing or changed retry output"):
            rebuild.process_history(work, [row])
        (cpu / name).write_bytes(b"<export/>")
        (retry / name).write_bytes(b"<export><nets/></export>")
        with self.assertRaisesRegex(ValueError, "missing or changed retry output"):
            rebuild.process_history(work, [row])
        shutil.copyfile(retry / name, cpu / name)
        rebuild.process_history(work, [row])
        for bad, message in ((dict(row, exit=1), "unexpected native exit"),
                             (dict(row, args=args[:-1] + ["ISP.kicad_sch"]), "unexpected native command")):
            self.assertNotEqual(bad, row)
            rebuild.dump(event, bad)
            with self.assertRaisesRegex(ValueError, message):
                rebuild.process_history(work, [bad])

    def test_rebuild_inputs(self):
        with patch.object(sys, "path", [str(engine.ROOT/"scripts/eda"), *sys.path]):
            import head_rebuild as rebuild
        routing = rebuild.router.ROUTING
        fit = rebuild.fit.STUDY
        row = cases.load(routing/"signal.json")
        row["input"] = "0"*64
        with patch.object(rebuild, "read", return_value=row):
            with self.assertRaisesRegex(ValueError, "signal input drift"):
                rebuild.verify_signal(routing)
        study = cases.load(fit/"fit.json")
        study["exchange"]["near"]["project"] = study["exchange"]["offset"]["project"]
        with patch.object(rebuild, "read", return_value=study):
            with self.assertRaisesRegex(ValueError, "wrong physical trial near"):
                rebuild.physical_signature(fit, rebuild.REVIEW, routing)

    def test_timing_under_unicode_path(self):
        import flow_timing
        path = self.folder/"试装 甲"/"控制"
        self.assertEqual(self.invoke("--only","channels","--out",path),0)
        box = cases.load(path/"status.json")["cases"]["channels"]
        self.assertEqual(box["state"],"verified")
        actual = path/box["folder"]/"payload"/"timing.smt2"
        self.assertTrue(actual.is_file() and actual.stat().st_size>0)
        def changed(work):
            shutil.copyfile(actual.parent/"flow_timing.json",work/"flow_timing.json")
            target = work/"timing.smt2"
            shutil.copyfile(actual,target)
            self.assertEqual(target.read_bytes(),actual.read_bytes())
            target.write_text("(assert true)","utf8")
            self.assertNotEqual(target.read_bytes(),actual.read_bytes())
        bad = self.folder/"试装 乙"/"控制"
        with patch.object(flow_timing,"run",changed):
            code = self.invoke("--only","channels","--out",bad)
        result = cases.load(bad/"status.json")["cases"]["channels"]
        self.assertEqual(code,1,result)
        self.assertEqual(result["state"],"rejected")
        self.assertIn("SMT export",result["reason"])

    def test_film_tools(self):
        import engineering_setup as setup
        tools = self.folder / "ffmpeg-9.1-essentials_build/bin"
        tools.mkdir(parents=True)
        source = setup.PACKAGES["ffmpeg"]
        self.assertEqual(set(source["include"]),set(source["files"]))
        for name in ("ffmpeg.exe","ffprobe.exe"):
            (tools / name).write_bytes(b"damaged executable")
        with self.assertRaisesRegex(RuntimeError,"checksum mismatch"):
            setup.validate_tool(self.folder,"ffmpeg")
        with patch.object(setup, "provide", return_value=self.folder), patch.object(setup, "run", side_effect=[
                "ffmpeg version 9.1-essentials_build-www.gyan.dev Copyright", "ffprobe version unrelated"]):
            with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(RuntimeError,"unexpected ffprobe"):
                setup.films(None,Path(sys.executable))

    def test_archive_identity_and_pointer(self):
        import engineering_setup as setup
        options = SimpleNamespace(root=self.folder,cache=self.folder,suite="head",mode="check",offline=True)
        with self.assertRaisesRegex(RuntimeError,"offline archive missing"):
            setup.archive(options,"7zr")
        source = self.folder/setup.PACKAGES["7zr"]["file"]
        source.write_bytes(b"truncated archive")
        with self.assertRaisesRegex(RuntimeError,"checksum mismatch"):
            setup.archive(options,"7zr")
        with self.assertRaisesRegex(RuntimeError,"missing tool kicad"):
            setup.provide(options,"kicad")
        with patch.object(setup,"REPO",self.folder):
            with self.assertRaisesRegex(RuntimeError,"missing tracked file"):
                setup.lfs(options)
            model = self.folder/setup.ASSEMBLY
            model.parent.mkdir(parents=True)
            study = cases.load(engine.ROOT/engine.MECHANICS/"stack.json")
            native = engine.ROOT/setup.ASSEMBLY
            size = native.stat().st_size if native.is_file() else 0
            model.write_text(f"version https://git-lfs.github.com/spec/v1\noid sha256:{study['check']['sha']}\nsize {size}\n","ascii")
            with self.assertRaisesRegex(RuntimeError,"LFS pointer"):
                setup.lfs(options)

    def test_independent_evidence(self):
        from compare_engineering_runs import compare
        other = self.folder/"other"
        self.assertEqual(self.invoke("--only","drive","--out",self.run_dir),0)
        shutil.copytree(self.run_dir,other)
        with patch.dict(engine.SUITES,{"single":["drive"]}):
            with self.assertRaisesRegex(cases.Rejected,"same underlying attempt"):
                compare([self.run_dir,other],"single")
            independent = self.folder/"independent"
            self.assertEqual(self.invoke("--only","drive","--out",independent),0)
            result = compare([self.run_dir,independent],"single")
            self.assertEqual(result["suite"],"single")
            with self.assertRaisesRegex(cases.Rejected,"expected head suite"):
                compare([self.run_dir,independent],"head")
            (self.payload("drive")/"spring.npz").write_bytes(b"bad spring")
            with self.assertRaisesRegex(cases.Rejected,"payload drift"):
                compare([self.run_dir,independent],"single")

    def test_stale_dependency(self):
        self.assertEqual(self.invoke("--only","impact","terrain","--out",self.run_dir),0)
        item = engine.CASES["inventory"]
        with patch.dict(engine.CASES,{"inventory":replace(item,inputs=item.inputs+engine.fixture("supports.json"))}):
            self.assertEqual(self.invoke("--resume",self.run_dir),0)
            one = self.results()
            self.assertEqual({k for k,r in one.items() if r["reused"]},{"terrain"})
        self.assertEqual(self.invoke("--resume",self.run_dir),0)
        self.assertTrue(all(v["reused"] for v in self.results().values()))
        self.assertNotEqual(self.results()["impact"]["id"],one["impact"]["id"])


if __name__ == "__main__":
    unittest.main()
