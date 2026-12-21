// Aggregate only. Usage: node tools/audit_legacy.cjs ExampleDB.MDB [ExportData]
const fs = require("node:fs");
const path = require("node:path");
const MDBReader = require("mdb-reader").default;
const {read,gridCheck} = require("../psa_translator/mdb_reader.cjs");
const [file,folder] = process.argv.slice(2);
const rows = read(new MDBReader(fs.readFileSync(file)), "all").filter(r => r.array_length === 70);
if (!rows.length) throw Error("No 70-entry records");
const checks = {rows:rows.length, unique_arrays:new Set(rows.map(r=>JSON.stringify(r.std_volume_pct))).size,
    layouts:{}, occupied:new Set(), percentile_count:0, hits:{}, max_mean_error_pct:0};
for (const r of rows) {
    const layout = r.application + "/" + (r.display.inferred_count ?? "unresolved");
    checks.layouts[layout] = (checks.layouts[layout] ?? 0) + 1;
    const v = r.std_volume_pct;
    v.forEach((x,i)=>{if (x > 0) checks.occupied.add(i);});
    checks.percentile_count += r.percentiles.length;
    for (const [name,values,shift] of [["nominal",v,0],["minus_one",v,-1],["plus_one",v,1],
                                      ["reversed",v.toReversed(),0]]) {
        const result = gridCheck(values,r.percentiles,r.summary_um,shift);
        checks.hits[name] = (checks.hits[name] ?? 0) + result.percentile_hits;
        if (name === "nominal")
            checks.max_mean_error_pct = Math.max(checks.max_mean_error_pct,result.max_mean_error_pct);
    }
}
checks.occupied = [...checks.occupied].sort((a,b)=>a-b);
if (folder) {
    checks.dat_layouts = {};
    for (const file of fs.readdirSync(folder).filter(f=>/\.dat$/i.test(f))) {
        // Only the observed en-US, 637-line layout. Bounds are inclusive.
        const lines = fs.readFileSync(path.join(folder,file),"latin1").trimEnd().split(/\r\n?|\n/);
        const key = lines.length === 637 && lines[0] === "en-US" && lines[24] === "14"
            ? [lines[347], lines[348], lines[431], lines[432], lines[84], lines[85]].join("/")
            : "unrecognized";
        checks.dat_layouts[key] = (checks.dat_layouts[key] ?? 0) + 1;
    }
}
console.log(JSON.stringify(checks,null,2));
