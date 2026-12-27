"""Format SQL literals in place, preserving Python interpolation and bind names."""

import argparse
import ast
import json
import re
import subprocess
from pathlib import Path
from textwrap import indent

ROOT = Path(__file__).resolve().parent
SQL = re.compile(
    r"^(?:(?:SELECT|INSERT INTO|DELETE FROM|UPDATE|WITH|TRUNCATE|ALTER TABLE|SET TRANSACTION|"
    r"CREATE|FROM|AND|ORDER BY|GROUP BY)\s|,\s*ARRAY\(|DATE\s*\(\()",
    re.IGNORECASE,
)
FORMAT = """
const { format } = require("sql-formatter");
const inputs = JSON.parse(require("fs").readFileSync(0, "utf8"));
const options = {
    language: "postgresql", keywordCase: "upper", functionCase: "upper",
    dataTypeCase: "upper", paramTypes: {named: [":"]}, tabWidth: 4,
    linesBetweenQueries: 1, expressionWidth: 80
};
console.log(JSON.stringify(inputs.map(sql => format(sql, options))));
"""


def literals(tree):
    if isinstance(tree, (ast.Constant, ast.JoinedStr)):
        if isinstance(tree, ast.JoinedStr) or isinstance(tree.value, str):
            yield tree
        return
    for child in ast.iter_child_nodes(tree):
        yield from literals(child)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    entries = []
    files = {}
    for path in [*ROOT.glob("src/*.py"), *ROOT.glob("migrations/versions/*.py")]:
        source = path.read_text()
        files[path] = source
        lines = source.splitlines(keepends=True)
        for node in literals(ast.parse(source)):
            raw = ast.get_source_segment(source, node)
            dynamic = isinstance(node, ast.JoinedStr)
            text = (
                re.sub(
                    r"""^f(?P<q>"{3}|'{3}|"|')(.*)(?P=q)$""",
                    r"\2",
                    raw,
                    flags=re.DOTALL,
                )
                if dynamic
                else node.value
            )
            if not SQL.match(text.strip()):
                continue
            expressions = []

            def mask(match, expressions=expressions):
                expressions.append(match.group())
                return f"kotobaexpr{len(expressions)}"

            sql = re.sub(r"\{[^{}]+\}", mask, text.strip()) if dynamic else text.strip()
            start = sum(map(len, lines[: node.lineno - 1])) + len(
                lines[node.lineno - 1].encode()[: node.col_offset].decode()
            )
            entries.append((path, start, raw, text, dynamic, expressions, sql))
    result = subprocess.run(
        ["node", "-e", FORMAT],
        cwd=ROOT.parent / "frontend",
        input=json.dumps([e[-1] for e in entries]),
        text=True,
        stdout=subprocess.PIPE,
        check=True,
    )
    changed = set()
    for entry, sql in reversed(
        list(zip(entries, json.loads(result.stdout), strict=True))
    ):
        path, start, raw, text, dynamic, expressions, _ = entry
        for i, expr in enumerate(expressions, 1):
            sql = sql.replace(f"kotobaexpr{i}", expr)
        sql = re.sub(
            r"(?m)^( *)(FROM|WHERE|UPDATE|SET|RETURNING|LIMIT|OFFSET|ORDER BY|GROUP BY|PARTITION BY|INSERT INTO|VALUES)\n    +",
            r"\1\2 ",
            sql,
        )
        sql = sql.replace("ANY (", "ANY(").replace(") [1]", ")[1]")
        sql = re.sub(r"(?m)^( *)SELECT\n +(?=\S[^,\n]*$)", r"\1SELECT ", sql)
        sql = re.sub(r"FILTER \(\n +WHERE ([^\n]+)\n +\)", r"FILTER (WHERE \1)", sql)
        sql = re.sub(r"(?m)^( *),\n +ARRAY", r"\1, ARRAY", sql)
        sql = sql.replace("EXTENSION if NOT EXISTS", "EXTENSION IF NOT EXISTS")
        sql = sql.replace("date ((", "DATE((").replace(" at TIME ZONE", " AT TIME ZONE")
        # Refuse any change to quoted values, parameters or Python expressions.
        protected = r"'(?:''|[^'])*'|(?<!:):[a-zA-Z_]\w*|\{[^{}]+\}"
        if re.findall(protected, sql) != re.findall(protected, text):
            raise ValueError(f"Unsafe SQL formatting change in {path}")
        prefix = "f" if dynamic else ""
        if "\n" not in sql and len(sql) < 75:
            sql = (
                (" " if text.startswith(" ") else "")
                + sql
                + (" " if text.endswith(" ") else "")
            )
            replacement = prefix + json.dumps(sql, ensure_ascii=False)
        else:
            line = files[path][:start].split("\n")[-1]
            pad = " " * (len(line) - len(line.lstrip()))
            replacement = (
                prefix + '"""\n' + indent(sql, pad + "    ") + "\n" + pad + '"""'
            )
        if replacement != raw:
            changed.add(path)
            files[path] = (
                files[path][:start] + replacement + files[path][start + len(raw) :]
            )
    for path in sorted(changed):
        print(path.relative_to(ROOT))
        if not args.check:
            ast.parse(files[path])
            path.write_text(files[path])
    print(f"Checked {len(entries)} SQL literals.")
    return int(args.check and bool(changed))


if __name__ == "__main__":
    raise SystemExit(main())
