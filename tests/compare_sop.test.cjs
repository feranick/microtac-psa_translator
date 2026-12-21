const test = require('node:test');
const assert = require('node:assert/strict');
const compare = require('../tools/compare_sop.cjs');

function fixture() {
    const ids = [4, 7];
    const configs = ids.map(meas_cfg_id => ({meas_cfg_id}));
    const tables = {
        M_MEASUREMENT_CFG: ids.map(id => ({meas_cfg_id:id, bench_type:14,
            cfg_name:id===4?'LAST USED':'base', prev_config_name:'base'})),
        M_ANALYSIS_CFG: ids.map(id => ({meas_cfg_id:id,particle_cfg_id:id,carrier_cfg_id:id})),
        M_PARTICLE_CFG: ids.map(id => ({particle_cfg_id:id,particle_name:'Example'})),
        M_CARRIER_CFG: ids.map(id => ({carrier_cfg_id:id})),
        M_SDC_MEASUREMENT: ids.map(id => ({meas_cfg_id:id,SdcCfgId:2})),
        M_SDC_CFG: [{CfgId:2}],
        M_PERSPECTIVE_CFG: ids.map(id => ({meas_cfg_id:id, percentile_id:id,percentile_size_id:id+1})),
        M_ARRAY: [4,5,7,8].map(array_id => ({array_id})),
        M_IDENTIFIERS: configs, M_TIMING: configs, M_DRYFEEDER_CFG: configs
    };
    tables.M_ARRAY_ITEM = tables.M_ARRAY.flatMap(({array_id}) =>
        Array.from({length:10}, (_,i) => ({array_id,item_id:i,item_value:i}))).reverse();
    return tables;
}
test('compare values through independent references and sorted item keys', () => {
    const t=fixture();
    assert.deepEqual(compare(k=>t[k],'base').differences,{});
    t.M_PARTICLE_CFG[0].particle_name='New';
    t.M_ARRAY_ITEM[0].item_value=42;
    assert.deepEqual(Object.keys(compare(k=>t[k],'base').differences),['particle.particle_name','sizePercent.values']);
});
test('reject ambiguous bases, missing array entries and unrelated last-used settings', () => {
    for (const change of [t=>t.M_MEASUREMENT_CFG.push(t.M_MEASUREMENT_CFG[1]),
        t=>t.M_ARRAY_ITEM.pop(), t=>t.M_MEASUREMENT_CFG[0].prev_config_name='other']) {
        const t=fixture();
        change(t);
        assert.throws(()=>compare(k=>t[k],'base'));
    }
});

test('two exact saved names resolve independently of LAST USED', () => {
    const t = fixture();
    t.M_MEASUREMENT_CFG[0].cfg_name = 'other';
    const result = compare(k=>t[k],'base',14,'other');
    assert.deepEqual(result.differences,{});
    assert.equal(result.other,'other');
    assert.throws(()=>compare(k=>t[k],'base',14,'oth'));
});
