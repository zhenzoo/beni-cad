import os
import json

fcc_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "reference", "fcc")
img_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web", "assets", "evidence", "fcc")
os.makedirs(img_dir, exist_ok=True)

# Check which PDF library is installed
lib = None
for mod in ["fitz", "pypdf", "pdfplumber", "pypdfium2"]:
    try:
        __import__(mod)
        lib = mod
        break
    except ImportError:
        pass
print("PDF_LIB:", lib)

if lib == "fitz":
    import fitz
    summary = {}
    for fn in sorted(os.listdir(fcc_dir)):
        if not fn.endswith(".pdf"):
            continue
        p = os.path.join(fcc_dir, fn)
        doc = fitz.open(p)
        pages_text = []
        for i, page in enumerate(doc):
            t = page.get_text("text")
            pages_text.append(f"--- PAGE {i+1} ---\n{t}")
            # Render images for id_label and antenna reports (first 6 pages max each)
            if (fn.startswith("id_label") or fn.startswith("ant_gain")) and i < 6:
                pix = page.get_pixmap(dpi=150)
                out_png = os.path.join(img_dir, f"{os.path.splitext(fn)[0]}_p{i+1}.png")
                pix.save(out_png)
        full_txt = "\n".join(pages_text)
        open(os.path.join(fcc_dir, fn + ".txt"), "w", encoding="utf-8").write(full_txt)
        summary[fn] = {"pages": len(doc), "chars": len(full_txt), "preview": full_txt[:1200]}
    print(json.dumps({k: {"pages": v["pages"], "chars": v["chars"]} for k, v in summary.items()}, indent=2))
    for k in ["id_label.pdf", "ant_gain_1.pdf", "ant_gain_bt_wifi.pdf", "ant_gain_wbt.pdf"]:
        if k in summary:
            print(f"\n================ {k} ================")
            print(summary[k]["preview"])
elif lib == "pypdf":
    from pypdf import PdfReader
    for fn in sorted(os.listdir(fcc_dir)):
        if not fn.endswith(".pdf"):
            continue
        r = PdfReader(os.path.join(fcc_dir, fn))
        txt = "\n".join(f"--- PAGE {i+1} ---\n" + (pg.extract_text() or "") for i, pg in enumerate(r.pages))
        open(os.path.join(fcc_dir, fn + ".txt"), "w", encoding="utf-8").write(txt)
        print(f"{fn}: {len(r.pages)} pages, {len(txt)} chars")
        if fn.startswith(("id_label", "ant_gain")):
            print(txt[:1000])
else:
    print("NO_PDF_LIB_FOUND")
