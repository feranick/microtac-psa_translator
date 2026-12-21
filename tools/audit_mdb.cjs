// Offline archive inventory. Emit aggregate counts only. Requires mdb-reader 3.2.2.
const fs = require("node:fs");
const path = require("node:path");
const { default: MDBReader } = require("mdb-reader");
const folder = process.argv[2];
if (!folder) throw new Error("Expected a folder of local MDB copies");
const files = fs.readdirSync(folder).filter(name => /\.mdb$/i.test(name));
if (!files.length) throw new Error("No MDB files found");
const totals = {files: files.length, populated: 0, rows: 0, finiteMeans: 0, near100: 0, lengths: {}};
for (const name of files) {
    const db = new MDBReader(fs.readFileSync(path.join(folder, name)));
    const rows = db.getTable("R_S3_CALC").getData();
    const arrays = new Map();
    for (const {array_id, item_value} of db.getTable("R_ARRAY_ITEM").getData()) {
        if (!arrays.has(array_id)) arrays.set(array_id, []);
        arrays.get(array_id).push(item_value);
    }
    if (rows.length) totals.populated++;
    for (const row of rows) {
        totals.rows++;
        if ([row.std_ma, row.std_mn, row.std_mv].every(Number.isFinite)) totals.finiteMeans++;
        const values = arrays.get(row.std_vol_id) ?? [];
        totals.lengths[values.length] = (totals.lengths[values.length] ?? 0) + 1;
        if (values.every(Number.isFinite) &&
            Math.abs(values.reduce((a, b) => a + b, 0) - 100) < 0.001) totals.near100++;
    }
}
console.log(JSON.stringify(totals));
