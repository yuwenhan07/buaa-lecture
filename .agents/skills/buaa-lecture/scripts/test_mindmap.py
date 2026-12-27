"""Offline contract tests. Run from either installed skill, no Xmind or course account required."""
import base64
import copy
import io
import json
from pathlib import Path
import re
import tempfile
import unittest
import zipfile

from library import build_library, lesson_data
from focus import build_focus
from mapbook import combine, read_book, validate, walk, write_new
from mindmap import build_map, public_outline
from notemath import plain_math


def lesson():
    cards = []
    for n, branch in enumerate(["怎样看 <A>？","怎样估计？","怎样看 <A>？"]):
        node = dict(branch=branch, term=f"符号 {n}", point=f"条件 {n} 成立", trap="不要漏掉边界")
        cards.append(dict(node=node, title=f"例 {n}", summary=r"给定 \(X\sim N(0,1)\)", ref=f"e{n}",
                          steps=[dict(title="代入",why=r"\(X^2\ge 0\)",ai=True,ref=f"e{n}")],
                          quiz=dict(q="换个值呢？", a="仍非负", ref=f"e{n}")))
    return dict(title="测试课", lead="演示", note="虚构课堂", mindmap="怎样理解？", answer="分两步",
                takeaways={"怎样看 <A>？":"观察符号","怎样估计？":"比较两个量"},
                cards=cards, url="https://example.invalid/private",
                evidence=[dict(id=f"e{i}",t=i*60,kind="related",basis="work-only") for i in range(3)])


class MapTest(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.folder = Path(d.name)
        self.data = lesson()
        self.ids = ["k1","k2","k3"]

    def create(self, name="第 1 讲", local=False):
        folder = self.folder/name
        folder.mkdir()
        book = folder/("lesson.xmind" if local else "index.xmind")
        page = folder/"index.html"
        partial, blob = build_map(self.data, self.ids, local_file="lesson.xmind" if local else None)
        write_new(book,blob)
        if local:
            page.write_text('<script src="pack.js"></script>',encoding="utf8")
            (folder/"pack.js").write_text("window.PACK = "+json.dumps({"tree":partial})+";\n",encoding="utf8")
        else:
            page.write_text(partial,encoding="utf8")
        return dict(file=book,page=page,title=name,group="估计")

    def test_order_time_zero_and_notes(self):
        item = self.create()
        html = item["page"].read_text(encoding="utf8")
        self.assertNotIn("<A>",html)
        self.assertEqual(re.findall('class="mm-leaf" data-n="([0-9]+)"',html),["1","3","2"])
        encoded = re.search(r'base64,([^"]+)',html)[1]
        sheet, = read_book(io.BytesIO(base64.b64decode(encoded)))
        self.assertEqual(sheet,read_book(item["file"])[0])
        all_text = json.dumps(sheet,ensure_ascii=False)
        for forbidden in ("work-only","example.invalid","相关 相关片段"):
            self.assertNotIn(forbidden,all_text+html)
        root = sheet["rootTopic"]
        self.assertEqual(root["notes"]["plain"]["content"].splitlines()[2],"分两步")
        notes = [t["notes"]["plain"]["content"] for t in walk(root)]
        self.assertIn("00:00:00",notes[2])
        self.assertIn("仍非负",notes[2])
        self.assertIn("X²≥ 0",notes[2])
        self.assertIn("AI 补充",notes[2])
        self.assertIn("易错点",notes[2])

    def test_missing_nodes_and_legacy(self):
        self.assertEqual(build_map({"cards":[{}]},["a"]),("",None))
        for bad in ("缺卡","多写分支","空词","未知证据"):
            d = copy.deepcopy(self.data)
            if bad=="缺卡": del d["cards"][1]["node"]
            if bad=="多写分支": d["takeaways"]["多余"]="多余"
            if bad=="空词": d["cards"][0]["node"]["term"]=" "
            if bad=="未知证据": d["cards"][2]["ref"]="bad"
            with self.assertRaises(ValueError, msg=bad):
                build_map(d,self.ids)
        with self.assertRaises(ValueError):
            build_map(self.data,["a","a","b"])
        del self.data["answer"], self.data["takeaways"]
        self.assertTrue(build_map(self.data,self.ids)[1])

    def test_local_anchors_and_untimed_page(self):
        card=dict(node=dict(branch="定义",term="条件",point="检查假设"),
                  rows=[dict(source="slide",refs=["pdf"],text="见课件")])
        d=dict(cards=[card],mindmap="为什么？",evidence=[dict(id="pdf",kind="slide",img="no-copy.jpg")])
        def primary():
            return public_outline(d,["t"])["groups"][0]["leaves"][0]["time"]
        self.assertEqual(primary(),"")
        d["evidence"].extend([dict(id="v",t=31,kind="slide"),dict(id="b",t=124,kind="board")])
        card["rows"].append(dict(source="board",refs=["v","b"],text="画面"))
        self.assertEqual(primary(),"00:00:31")
        card["node"]["ref"]="b"
        self.assertEqual(primary(),"00:02:04")
        card["node"]["ref"]="pdf"
        with self.assertRaises(ValueError):
            primary()
        card["rows"].pop()
        card["node"]["ref"]="b"
        with self.assertRaises(ValueError):
            primary()

    def test_native_workbook(self):
        first, second = self.create(),self.create("第 2 讲",True)
        sheets = read_book(io.BytesIO(combine("课程",[first,second],takeaways={"估计":"先看条件"})))
        self.assertEqual([s["title"] for s in sheets],["课程总览","第 1 讲","第 2 讲"])
        roots=[sheet["rootTopic"] for sheet in sheets]
        forwards = [t["href"] for t in walk(roots[0]) if "href" in t]
        self.assertEqual(forwards,["xmind:#"+t["id"] for t in roots[1:]])
        self.assertTrue(all(r["href"]=="xmind:#"+roots[0]["id"] for r in roots[1:]))
        with self.assertRaises(ValueError):
            combine("重复",[first,first])
        with self.assertRaises(FileExistsError):
            write_new(first["file"],b"")
        roots[1]["href"]="xmind:#broken"
        with self.assertRaises(ValueError):
            validate(sheets)

    def test_edited_single_and_attachment_guard(self):
        original = self.create()["file"]
        def saved(add_file):
            buf=io.BytesIO()
            with zipfile.ZipFile(original) as src,zipfile.ZipFile(buf,"w") as z:
                for f in src.namelist():
                    obj=json.loads(src.read(f))
                    if f=="metadata.json": obj["creator"]={"name":"Vana"}
                    if f=="content.json": obj[0]["rootTopic"]["title"]="人工修订"
                    z.writestr(f,json.dumps(obj))
                z.writestr("Thumbnails/thumbnail.png",b"")
                if add_file: z.writestr("resources/figure.png",b"")
            return buf
        with self.assertRaises(ValueError):
            combine("课程",[dict(file=saved(False))])
        workbook=combine("课程",[dict(file=saved(False))],with_edits=True)
        self.assertEqual(read_book(io.BytesIO(workbook))[1]["rootTopic"]["title"],"人工修订")
        with self.assertRaises(ValueError):
            combine("课程",[dict(file=saved(True))],with_edits=True)

    def test_static_library_and_version_mismatch(self):
        items=[self.create(),self.create("第二讲 A&B",True)]
        dest=self.folder/"汇总/index.html"
        plan=dict(title="课程",lessons=items,note="<script>bad()</script>")
        build_library(dest,[plan],verbose=False)
        page=dest.read_text(encoding="utf8")
        self.assertEqual(page.count('class="hit"'),6)
        self.assertNotIn("<script>bad()",page)
        self.assertNotIn("work-only",page)
        self.assertIn("A%26B/index.html#k3",page)
        with self.assertRaises(FileExistsError):
            build_library(dest,[plan],verbose=False)
        items[1]["page"]=items[0]["page"]
        bad=self.folder/"bad/index.html"
        with self.assertRaises(ValueError):
            build_library(bad,[plan],verbose=False)
        self.assertFalse(bad.exists())

    def test_fresh_directory_and_incomplete_summary(self):
        item = self.create()
        out = self.folder / "新建目录" / "第一章.xmind"
        write_new(out, combine("第一章", [item]))
        self.assertEqual(len(read_book(out)), 2)
        for key in ("answer", "takeaways"):
            data = copy.deepcopy(self.data)
            del data[key]
            with self.assertRaisesRegex(ValueError, "answer"):
                build_map(data, self.ids)

    def test_curated_topic_across_lectures(self):
        a, b = self.create(), self.create("第二讲 & 复习", True)
        a["key"], b["key"] = "a", "b"
        items = [dict(n=2, source="a", term="符号 1", point="比较后 <改写>", why="解释一"),
                 dict(n=3, source="b", term="符号 2", why="解释二")]
        plan = dict(title="小专题", lead="带问题复习", mindmap="如何区别？", answer="先看假设",
                    lessons=[a,b], groups=[dict(question="选哪些？",answer="要看条件",items=items)],
                    quiz=dict(q="问题", a="参考答案"))
        root = self.folder/"复习"
        out, index = root/"对比.html", root/"index.html"
        build_focus(out,plan,index=index,verbose=False)
        native = out.with_suffix(".xmind")
        data = lesson_data(dict(file=native))
        self.assertTrue(data["focus"])
        self.assertEqual(data["hits"][2]["point"],"条件 2 成立")
        self.assertIn("解释一",data["hits"][1]["notes"])
        self.assertIn("条件 1 成立",data["hits"][1]["notes"])
        self.assertIn("相关片段　00:01:00",data["hits"][1]["notes"])
        self.assertIn("参考答案",read_book(native)[0]["rootTopic"]["notes"]["plain"]["content"])
        page = out.read_text(encoding="utf8")
        self.assertNotIn("work-only",page)
        self.assertNotIn("<改写>",page)
        self.assertIn("index.html#k2",page)
        self.assertIn("index.html#k3",page)
        self.assertNotIn("index.html#k1",page)
        build_library(index,[dict(title="复习",lessons=[a,b])],focus_pages=[out],verbose=False)
        self.assertIn("专题选读",index.read_text(encoding="utf8"))
        with self.assertRaises(FileExistsError):
            build_focus(out,plan,verbose=False)
        for change in (dict(term="已改名"),dict(source="b",n=3,term="符号 2"),dict(n=0),dict(n=True)):
            broken = copy.deepcopy(plan)
            broken["groups"][0]["items"][0].update(change)
            with self.assertRaises(ValueError):
                build_focus(root/"无效.html",broken,verbose=False)
            self.assertFalse((root/"无效.xmind").exists())

    def test_math_or_original(self):
        self.assertEqual(plain_math(r"\(X^T V^{-1}X\)"),"Xᵀ V⁻¹X")
        self.assertEqual(plain_math(r"\(A=\begin{pmatrix}1&2\\3&4\end{pmatrix}\)"),"A=[[1, 2], [3, 4]]")
        self.assertEqual(plain_math(r"\(\frac1nS\)"),"(1/n)S")
        for formula in (r"\(\unknown{a}\)",r"\(\frac{1}{\broken}\)",r"\(x^{2\)",r"\(\sqrt[3]{x}\)"):
            self.assertEqual(plain_math(formula),formula)


if __name__=="__main__":
    unittest.main()
