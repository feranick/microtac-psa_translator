// Compare two saved or saved and last-used measurement settings in an offline config.mdb copy.
// stdout can include local sample identifiers. Never infer the current UI from LAST USED.
const fs = require('node:fs');
const {isDeepStrictEqual} = require('node:util');

function compare(read, name, bench = 14, other = 'LAST USED') {
    function one(table, key, value) {
        const rows = read(table).filter(row => row[key] === value);
        if (rows.length !== 1) throw new Error(`Expected one ${table} row for ${key}`);
        const {[key]: ignored, ...settings} = rows[0];
        return settings;
    }
    function array(id) {
        const header = one('M_ARRAY', 'array_id', id);
        const items = read('M_ARRAY_ITEM').filter(x => x.array_id === id)
            .sort((a,b) => a.item_id - b.item_id);
        if (items.length !== 10 || items.some((x,i) => x.item_id !== i || !Number.isFinite(x.item_value)))
            throw new Error('Expected ten ordered perspective entries');
        return {...header, values: items.map(x => x.item_value)};
    }
    function load(label) {
        const matching = read('M_MEASUREMENT_CFG').filter(x =>
            x.cfg_name === label && x.bench_type === bench && !x.is_deleted);
        if (matching.length !== 1) throw new Error('Missing or ambiguous measurement setup');
        const {meas_cfg_id, cfg_name, ...measurement} = matching[0];
        if (label === 'LAST USED' && measurement.prev_config_name !== name)
            throw new Error('LAST USED refers to a different base');
        const byId = table => one(table, 'meas_cfg_id', meas_cfg_id);
        const {particle_cfg_id, carrier_cfg_id, ...analysis} = byId('M_ANALYSIS_CFG');
        const {percentile_id, percentile_size_id, ...perspective} = byId('M_PERSPECTIVE_CFG');
        const {SdcCfgId, ...sdc} = byId('M_SDC_MEASUREMENT');
        return {measurement, analysis, perspective, sdc,
            identifiers: byId('M_IDENTIFIERS'), timing: byId('M_TIMING'), dry: byId('M_DRYFEEDER_CFG'),
            particle: one('M_PARTICLE_CFG','particle_cfg_id',particle_cfg_id),
            carrier: one('M_CARRIER_CFG','carrier_cfg_id',carrier_cfg_id),
            delivery: one('M_SDC_CFG','CfgId',SdcCfgId),
            percentiles: array(percentile_id), sizePercent: array(percentile_size_id)};
    }
    if (!name || name === 'LAST USED') throw new Error('Provide a saved base name');
    const saved = load(name), last = load(other);
    const differences = {};
    let compared = 0;
    for (const group of Object.keys(saved)) {
        for (const field of new Set([...Object.keys(saved[group]), ...Object.keys(last[group])])) {
            const a = saved[group][field], b = last[group][field];
            compared++;
            if (!isDeepStrictEqual(a,b)) differences[group+'.'+field] = {saved:a, last:b};
        }
    }
    return {name, other, bench, compared, differences};
}
module.exports = compare;
if (require.main === module) {
    const {default: MDBReader} = require('mdb-reader');
    const db = new MDBReader(fs.readFileSync(process.argv[2]));
    console.log(JSON.stringify(compare(table => db.getTable(table).getData(),process.argv[3],14,process.argv[4]),null,2));
}
