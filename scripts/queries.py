import ctypes
import subprocess
import tempfile
import tomllib
from pathlib import Path

from tree_sitter import Language, Parser, Query, QueryCursor

manifest = tomllib.loads(Path("extension.toml").read_text())
config = tomllib.loads(Path("languages/cooklang/config.toml").read_text())
server = manifest["language_servers"]["cooklang"]
assert config["name"] == "Cooklang"
assert set(config["path_suffixes"]) == {"cook", "menu"}
assert config["line_comments"] == ["-- "]
assert {(p["start"], p["end"]) for p in config["brackets"] if p["close"]} == {
    ("{", "}"),
    ("[", "]"),
    ("(", ")"),
}
assert server["languages"] == [config["name"]]
assert server["language_ids"][config["name"]] == "cooklang"
grammar = manifest["grammars"][config["grammar"]]
with tempfile.TemporaryDirectory() as tmp:
    src = Path(tmp) / "src"
    subprocess.run(["git", "init", "-q", tmp], check=True)
    subprocess.run(
        ["git", "fetch", "--quiet", "--depth=1", grammar["repository"], grammar["rev"]],
        cwd=tmp,
        check=True,
    )
    subprocess.run(["git", "checkout", "-q", "FETCH_HEAD"], cwd=tmp, check=True)
    lib = Path(tmp) / "grammar.so"
    subprocess.run(
        [
            "cc",
            "-shared",
            "-fPIC",
            "-I",
            src,
            src / "parser.c",
            src / "scanner.c",
            "-o",
            lib,
        ],
        check=True,
    )
    load = ctypes.CDLL(str(lib)).tree_sitter_cooklang
    load.restype = ctypes.c_void_p
    # Match the language capsule returned by generated Python bindings.
    capsule = ctypes.pythonapi.PyCapsule_New
    capsule.restype = ctypes.py_object
    capsule.argtypes = (ctypes.c_void_p, ctypes.c_char_p, ctypes.c_void_p)
    language_capsule: object = capsule(load(), b"tree_sitter.Language", None)
    language = Language(language_capsule)
    parser = Parser(language)
    queries = {
        p.stem: Query(language, p.read_text())
        for p in Path("languages/cooklang").glob("*.scm")
    }


assert queries["injections"].pattern_settings(0)["language"] == "yaml"


def captures(source, query="highlights"):
    data = source.encode()
    root = parser.parse(data).root_node
    groups = QueryCursor(queries[query]).captures(root)
    return sorted(
        (
            node.start_byte,
            node.end_byte,
            name,
            data[node.start_byte : node.end_byte].decode(),
        )
        for name, nodes in groups.items()
        for node in nodes
    )


def check(source, expected, query="highlights"):
    # Find each expected token in order, counting UTF-8 bytes as Tree-sitter does.
    spans = []
    offset = 0
    for name, token in expected:
        start = source.encode().index(token.encode(), offset)
        offset = start + len(token.encode())
        spans.append((start, offset, name, token))
    actual = captures(source, query)
    assert actual == spans, (source, actual, spans)


salt = [("operator", "@"), ("variable", "salt")]
check(
    "Add @salt. Use #pan then @oil{1%tbsp}.",
    salt
    + [
        ("operator", "#"),
        ("type", "pan"),
        ("operator", "@"),
        ("variable", "oil"),
        ("number", "1"),
        ("operator", "%"),
        ("constant", "tbsp"),
    ],
)
check("Add -- hello\nUse @salt.", [("comment", "-- hello")] + salt)
for comment in ["[- aside -]", "[- a\nb -]"]:
    check(f"Mix {comment} with @salt.", [("comment", comment)] + salt)
check("= Soup\nAdd @salt.", [("title", "= Soup")] + salt)
check("@bad{\n\nAdd @salt.", [("operator", "@"), ("variable", "bad")] + salt)
check("~{\n\nAdd @salt.", [("operator", "~")] + salt)
check(
    "@oil{1%\n\nAdd @salt.",
    [("operator", "@"), ("variable", "oil"), ("number", "1"), ("operator", "%")] + salt,
)
check(
    "Use #large pot{2} and @brown sugar{1 1/2%cup}.",
    [
        ("operator", "#"),
        ("type", "large pot"),
        ("number", "2"),
        ("operator", "@"),
        ("variable", "brown sugar"),
        ("number", "1 1/2"),
        ("operator", "%"),
        ("constant", "cup"),
    ],
)
check(
    "Add @oil{1.5%kg} then ~{2 min}.",
    [
        ("operator", "@"),
        ("variable", "oil"),
        ("number", "1.5"),
        ("operator", "%"),
        ("constant", "kg"),
        ("operator", "~"),
        ("number", "2"),
        ("constant", "min"),
    ],
)
check(
    "@onion{1}(finely chopped) and @garlic{2}(crushed)",
    [
        ("operator", "@"),
        ("variable", "onion"),
        ("number", "1"),
        ("punctuation.bracket", "("),
        ("string", "finely chopped"),
        ("punctuation.bracket", ")"),
        ("operator", "@"),
        ("variable", "garlic"),
        ("number", "2"),
        ("punctuation.bracket", "("),
        ("string", "crushed"),
        ("punctuation.bracket", ")"),
    ],
)
check(
    "Wait ~soup{15%min} then ~{1/2%hr}.",
    [
        ("operator", "~"),
        ("function", "soup"),
        ("number", "15"),
        ("operator", "%"),
        ("constant", "min"),
        ("operator", "~"),
        ("number", "1/2"),
        ("operator", "%"),
        ("constant", "hr"),
    ],
)
check("> Note", [("comment.doc", "> Note")])
check(
    ">> key: value",
    [("property", ">> key"), ("punctuation.delimiter", ":"), ("string", "value")],
)
yaml = "---\ntitle: Soup\n---\nAdd @salt."
check(yaml, [("punctuation.special", "---")] * 2 + salt)
check(yaml, [("content", "title: Soup\n")], "injections")
check("\n" + yaml, [("content", "title: Soup\n")], "injections")
check(">> key: value", [], "injections")
check("---\ntitle: Soup\n\nAdd @salt.", [], "injections")
check("Add @salt.\n\n---\ntitle: Soup\n---\n", [], "injections")
check("@oil{1}(warm)", [("open", "("), ("close", ")")], "brackets")

assert captures("= Soup\nAdd @salt.", "outline") == [
    (0, 6, "item", "= Soup"),
    (0, 6, "name", "= Soup"),
]

check("@./café{}", [("operator", "@"), ("link_uri", "./café")])

fixtures = Path("tests/fixtures")
for path in fixtures.rglob("*"):
    if path.suffix in {".cook", ".menu"}:
        assert not parser.parse(path.read_bytes()).root_node.has_error, path
menu = (fixtures / "week.menu").read_text()
check(
    menu,
    [
        ("title", "= 2026-12-28"),
        ("operator", "@"),
        ("link_uri", "./mains/red soup"),
        ("operator", "@"),
        ("link_uri", "./sides/bread"),
        ("title", "= 2026-12-29"),
    ],
)
outline = captures(menu, "outline")
assert [(kind, text) for _, _, kind, text in outline] == [
    (kind, date)
    for date in ("= 2026-12-28", "= 2026-12-29")
    for kind in ("item", "name")
]
print("Cooklang queries and fixtures passed")
