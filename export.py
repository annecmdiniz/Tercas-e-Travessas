# -*- coding: utf-8 -*-
"""Exportação: memória em Word (pandoc → equações nativas OMML, editáveis) e tabelas em Excel/CSV."""
import io, os, tempfile
from report import to_markdown

HERE = os.path.dirname(os.path.abspath(__file__))
REF = os.path.join(HERE, "data", "referencia.docx")
NAVY = (0x1F, 0x2A, 0x44)


def _pandoc():
    import pypandoc
    return pypandoc


def make_reference(path=REF):
    """Documento de referência do pandoc com Arial, títulos em azul-marinho, tabelas com bordas finas."""
    import subprocess
    from docx import Document
    from docx.shared import Pt, RGBColor, Cm
    pp = _pandoc()
    data = subprocess.run([pp.get_pandoc_path(), "--print-default-data-file", "reference.docx"], capture_output=True).stdout
    doc = Document(io.BytesIO(data))
    for st in doc.styles:
        try:
            if st.font is not None:
                st.font.name = "Arial"
                rpr = st.element.get_or_add_rPr()
                rf = rpr.find("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}rFonts")
                if rf is None:
                    from docx.oxml import OxmlElement
                    rf = OxmlElement("w:rFonts"); rpr.append(rf)
                for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
                    rf.set("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}" + a.split(":")[1], "Arial")
        except Exception:
            pass
    for name, size in (("Normal", 10), ("Body Text", 10), ("First Paragraph", 10), ("Compact", 9),
                       ("Title", 16), ("Heading 1", 14), ("Heading 2", 12), ("Heading 3", 11), ("Heading 4", 10)):
        try:
            st = doc.styles[name]; st.font.size = Pt(size)
            if name.startswith("Heading") or name == "Title":
                st.font.color.rgb = RGBColor(*NAVY); st.font.bold = True
        except KeyError:
            pass
    for s in doc.sections:
        s.left_margin = s.right_margin = Cm(2.0); s.top_margin = s.bottom_margin = Cm(2.0)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    doc.save(path)
    return path


def _style_tables(docx_bytes):
    """Bordas finas cinza e cabeçalho cinza-claro em todas as tabelas."""
    from docx import Document
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Pt
    doc = Document(io.BytesIO(docx_bytes))
    for tb in doc.tables:
        tblPr = tb._tbl.tblPr
        borders = OxmlElement("w:tblBorders")
        for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
            el = OxmlElement(f"w:{edge}")
            el.set(qn("w:val"), "single"); el.set(qn("w:sz"), "4"); el.set(qn("w:color"), "8A94A6")
            borders.append(el)
        tblPr.append(borders)
        for i, row in enumerate(tb.rows):
            for cell in row.cells:
                for p in cell.paragraphs:
                    for r in p.runs:
                        r.font.size = Pt(8.5)
                if i == 0:
                    tcPr = cell._tc.get_or_add_tcPr()
                    shd = OxmlElement("w:shd"); shd.set(qn("w:val"), "clear"); shd.set(qn("w:fill"), "E6E9EF")
                    tcPr.append(shd)
                    for p in cell.paragraphs:
                        for r in p.runs: r.font.bold = True
    out = io.BytesIO(); doc.save(out)
    return out.getvalue()


def to_docx(blocks, title="Memória de cálculo"):
    pp = _pandoc()
    if not os.path.exists(REF):
        make_reference()
    with tempfile.TemporaryDirectory() as tmp:
        md = to_markdown(blocks, img_dir=tmp)
        out = os.path.join(tmp, "memoria.docx")
        pp.convert_text(md, "docx", format="markdown+tex_math_dollars+pipe_tables", outputfile=out,
                        extra_args=[f"--reference-doc={REF}", f"--resource-path={tmp}"])
        with open(out, "rb") as fh:
            data = fh.read()
    return _style_tables(data)


def ranking_xlsx(df_dict):
    """df_dict: {nome_aba: DataFrame}."""
    import pandas as pd
    b = io.BytesIO()
    with pd.ExcelWriter(b, engine="openpyxl") as w:
        for name, df in df_dict.items():
            df.to_excel(w, sheet_name=name[:31], index=False)
            ws = w.sheets[name[:31]]
            for col in ws.columns:
                ws.column_dimensions[col[0].column_letter].width = max(10, min(60, max(len(str(c.value or "")) for c in col) + 2))
    return b.getvalue()
