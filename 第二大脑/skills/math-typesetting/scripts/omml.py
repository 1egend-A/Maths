r"""Word（python-docx）里插入可编辑公式的最小工具集。

依赖：python-docx、latex2mathml、lxml；Office 自带的 MML2OMML.XSL。
用法：
    from omml import add_inline_math, add_equation
    add_inline_math(paragraph, r"\mu_j")
    add_equation(doc, r"\mathrm{Acc}=\frac{1}{N}\sum_{i=1}^{N}\mathbb{I}(\hat y_i=y_i)", 1)
"""

import glob
import os

import latex2mathml.converter as conv
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt
from lxml import etree

_XSL_CANDIDATES = [
    r"C:\Program Files\Microsoft Office\root\Office16\MML2OMML.XSL",
    r"C:\Program Files (x86)\Microsoft Office\root\Office16\MML2OMML.XSL",
    r"C:\Program Files\Microsoft Office\Office16\MML2OMML.XSL",
]
_XSL_CANDIDATES += glob.glob(r"C:\Program Files\Microsoft Office\root\Office*\MML2OMML.XSL")


def _transform():
    for path in _XSL_CANDIDATES:
        if os.path.exists(path):
            return etree.XSLT(etree.parse(path))
    raise FileNotFoundError("找不到 MML2OMML.XSL，请安装 Office 或改脚本里的路径")


TRANSFORM = _transform()


def latex_to_omml(latex):
    """LaTeX -> lxml 元素（m:oMath）。"""
    mml = conv.convert(latex)
    return TRANSFORM(etree.fromstring(mml)).getroot()


def add_inline_math(paragraph, latex):
    """把行内公式追加到已有段落末尾。"""
    paragraph._p.append(latex_to_omml(latex))
    return paragraph


def add_equation(doc, latex, number=None, tab_center=4675, tab_right=9350, line_pt=20):
    """新增一个居中、编号右对齐的显示公式段落（制表位单位：twip）。"""
    p = doc.add_paragraph()
    pf = p.paragraph_format
    from docx.enum.text import WD_LINE_SPACING
    pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    pf.line_spacing = Pt(line_pt)

    pPr = p._p.get_or_add_pPr()
    tabs = OxmlElement("w:tabs")
    for pos, val in ((tab_center, "center"), (tab_right, "right")):
        tab = OxmlElement("w:tab")
        tab.set(qn("w:val"), val)
        tab.set(qn("w:pos"), str(pos))
        tabs.append(tab)
    pPr.append(tabs)

    p.add_run("\t")
    p._p.append(latex_to_omml(latex))
    if number is not None:
        p.add_run("\t" + f"({number})")
    return p


if __name__ == "__main__":
    from docx import Document
    d = Document()
    p = d.add_paragraph("行内示例：")
    add_inline_math(p, r"\mu_j")
    add_equation(d, r"\mathrm{Acc}=\frac{1}{N}\sum_{i=1}^{N}\mathbb{I}(\hat y_i=y_i)", 1)
    d.save("omml_demo.docx")
    print("saved omml_demo.docx")
