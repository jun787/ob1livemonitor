# /// script
# requires-python = ">=3.11"
# dependencies = ["graphifyy==0.9.132"]
# ///
"""Build a source-only Graphify index for the single-page monitor."""

import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import sys

from graphify.build import build_from_json
from graphify.cluster import cluster
from graphify.export import to_json
from graphify.extract import extract

output = Path("graphify-out/graph.json")
output.parent.mkdir(exist_ok=True)
inputs = ["index.html", "README.md", "tools/topics.json", "tools/knowledge.py"]
if any(Path(p).is_symlink() for p in inputs):
    raise SystemExit("Refusing linked input")
hashes = {p: hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in inputs}
old = json.loads(output.read_text()) if output.exists() else {}
previous = old.get("inputs", {})


def query():
    if len(sys.argv) > 1:
        from graphify.__main__ import main

        sys.exit(main())


if hashes == previous:
    query()
    raise SystemExit(0)


def javascript():
    # Preserve original HTML line numbers while isolating inline JS.
    html = Path("index.html").read_text()
    blocks = list(re.finditer(r"<script\s*>(.*?)</script>", html, re.I | re.S))
    if not blocks or len(blocks) != len(re.findall(r"<script\b", html, re.I)):
        raise ValueError("Review new script tags before indexing")
    lines = [""] * len(html.splitlines())
    for block in blocks:
        start = html.count("\n", 0, block.start(1))
        body = block[1].splitlines()
        lines[start : start + len(body)] = body
    with tempfile.TemporaryDirectory() as folder:
        root = Path.cwd()
        try:
            os.chdir(folder)
            path = Path("index.js")
            path.write_text("\n".join(lines))
            path_bytes = path.read_bytes()
            data = extract([path], parallel=False)
        finally:
            os.chdir(root)
    if len(data["nodes"]) < 2 or data["failed_sources"]:
        raise ValueError("JavaScript extraction failed")
    for item in data["nodes"] + data["edges"]:
        item["source_file"] = "index.html"
        if item.get("label") == "index.js":
            item["label"] = "index.html"
    # Supplement Graphify's missing arrow functions and object method calls.
    import tree_sitter_javascript
    from tree_sitter import Language, Parser

    tree = Parser(Language(tree_sitter_javascript.language())).parse(path_bytes)
    if tree.root_node.has_error:
        raise ValueError("Invalid inline JavaScript")
    names = {n["label"].strip(".()"): n["id"] for n in data["nodes"]}
    pairs = {(e["source"], e["target"]) for e in data["edges"]}

    def walk(node, caller="index"):
        info = dict(
            source_file="index.html",
            source_location=f"L{node.start_point.row + 1}",
            _origin="ast",
        )
        value = node.child_by_field_name("value")
        if (
            node.type == "variable_declarator"
            and value
            and value.type == "arrow_function"
        ):
            name = node.child_by_field_name("name").text.decode()
            if name not in names:
                names[name] = "index_arrow_" + name.lower()
                data["nodes"].append(
                    dict(
                        id=names[name],
                        label=name + "()",
                        file_type="code",
                        _callable=True,
                        **info,
                    )
                )
                data["edges"].append(
                    dict(
                        source=caller,
                        target=names[name],
                        relation="contains",
                        confidence="EXTRACTED",
                        weight=1,
                        **info,
                    )
                )
            caller = names[name]
        elif node.type in ("function_declaration", "method_definition"):
            name = node.child_by_field_name("name").text.decode()
            caller = names.get(name, caller)
        elif node.type == "call_expression":
            fn = node.child_by_field_name("function").text.decode()
            if fn.startswith(("LiveCurve.", "liveHistory.", "decoderByChar.get(key).")):
                fn = fn.rsplit(".", 1)[-1]
            target = names.get(fn)
            if target and (caller, target) not in pairs:
                pairs.add((caller, target))
                data["edges"].append(
                    dict(
                        source=caller,
                        target=target,
                        relation="calls",
                        confidence="EXTRACTED",
                        weight=1,
                        **info,
                    )
                )
        for child in node.named_children:
            walk(child, caller)

    walk(tree.root_node)
    return data["nodes"], data["edges"]


if all(previous.get(p) == hashes[p] for p in ("index.html", "tools/knowledge.py")):
    nodes = [
        {k: v for k, v in n.items() if not k.startswith("community")}
        for n in old["nodes"]
        if n["source_file"] == "index.html"
    ]
    edges = [e for e in old["links"] if e["source_file"] == "index.html"]
else:
    nodes, edges = javascript()

symbols = {n["label"].strip(".()"): n["id"] for n in nodes}
topics = json.loads(Path("tools/topics.json").read_text())
parents = {}
for line, text in enumerate(Path("README.md").read_text().splitlines(), 1):
    match = re.match(r"^(#+) (.+)$", text)
    if not match:
        continue
    level, title = len(match[1]), match[2].strip()
    key = "readme_" + hashlib.sha256(title.encode()).hexdigest()[:12]
    info = dict(source_file="README.md", source_location=f"L{line}", _origin="semantic")
    nodes.append(dict(id=key, label=title, file_type="document", **info))
    if level > 1:
        edges.append(
            dict(
                source=parents[level - 1],
                target=key,
                relation="contains",
                confidence="EXTRACTED",
                weight=1,
                **info,
            )
        )
    parents[level] = key
    for name in topics.pop(title):
        edges.append(
            dict(
                source=key,
                target=symbols[name],
                relation="describes",
                confidence="INFERRED",
                confidence_score=0.85,
                weight=1,
                **info,
            )
        )
if topics:
    raise ValueError("Review outdated topics", list(topics))

graph = build_from_json(
    dict(nodes=nodes, edges=edges), root=str(Path.cwd()), directed=True
)
if len(graph) != len(nodes):
    raise ValueError("Unexpected missing or duplicate nodes")
with tempfile.TemporaryDirectory(dir=output.parent) as folder:
    tmp = Path(folder) / "graph.json"
    to_json(graph, cluster(graph), str(tmp), built_at_commit="")
    result = json.loads(tmp.read_text().replace('"index.js"', '"index.html"'))
    result["inputs"] = hashes
    tmp.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    tmp.replace(output)
print(len(graph), "nodes,", graph.number_of_edges(), "edges", file=sys.stderr)
query()
