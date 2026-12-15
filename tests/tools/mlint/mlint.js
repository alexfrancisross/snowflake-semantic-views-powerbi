// Parse-checks Power Query M files (.pq sections, .pqm/.query.pq expressions) with
// @microsoft/powerquery-parser and prints the first syntax error with its location.
//
// Usage (from the repo root):
//   npm install --prefix tests/tools/mlint
//   node tests/tools/mlint/mlint.js connector/src/*.pq connector/src/*.pqm
const fs = require("fs");
const PQP = require("@microsoft/powerquery-parser");

async function check(file) {
    const text = fs.readFileSync(file, "utf8");
    const result = await PQP.TaskUtils.tryLexParse(PQP.DefaultSettings, text);
    if (PQP.TaskUtils.isLexStageError(result) || PQP.TaskUtils.isParseStageError(result)) {
        const err = result.error;
        const inner = err.innerError ?? err;
        const token = inner.maybeFoundToken ?? inner.foundToken;
        const pos = token?.token?.positionStart ?? inner.graphemePosition ?? token?.positionStart;
        const where = pos ? `${pos.lineNumber + 1}:${pos.lineCodeUnit + 1}` : "?";
        console.log(`${file}:${where}: ${inner.message ?? err.message}`);
        return false;
    }
    console.log(`${file}: ok`);
    return true;
}

(async () => {
    let ok = true;
    for (const file of process.argv.slice(2)) ok = (await check(file)) && ok;
    process.exit(ok ? 0 : 1);
})();
