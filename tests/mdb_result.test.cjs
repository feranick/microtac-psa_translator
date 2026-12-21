const test = require("node:test");
const assert = require("node:assert/strict");
const {project,read,decode,legacyProjection,gridCheck} = require("../psa_translator/mdb_reader.cjs");
const p = {distribution_id:0, progression_id:0, pass_retain_option:0,
    upper_edge:1408, lower_edge:0.243};
const v = [50.008,30.006,19.986,...Array(69).fill(0)];

test("round, correct largest, then accumulate at upper edges", () => {
    const result = project(v,p);
    assert.equal(result.channels.length,50);
    assert.equal(result.correction_pct,-0.01);
    assert.deepEqual(result.channels.slice(0,3).map(x=>[x.channel_pct,x.passing_pct]),
        [[50,100],[30.01,50],[19.99,19.99]]);
    assert.equal(result.channels.at(-1).size_um,0.289);
    assert.throws(()=>project(v.slice(0,70),p));
});

test("do not force other displays or discard nonzero tails", () => {
    for (const change of [{distribution_id:1},{lower_edge:0.0215},{progression_id:2}])
        assert.ok(project(v,{...p,...change}).reason);
    assert.ok(project(v.toReversed(),p).reason);
    assert.ok(project([40.006,40.006,19.988,...v.slice(3)],p).reason);
    assert.throws(()=>project(v.slice(0,50),p));
    assert.throws(()=>project(v.with(4,NaN),p));
});

test("join by ID, honor item order, refuse missing and deleted records", () => {
    const rows = {
        IDENTIFIERS:[{run_data_id:7,title:"Test"}], SECURITY:[{run_data_id:7,acquire_date:new Date("2025-01-02T11:23:45Z")}],
        S3_COLLECT:[{run_data_id:7,transmission:0.95,dv:0.12,background_flux_id:2,flux_id:3}],
        TIMING:[{run_data_id:7,run_time:40}], ANALYSIS:[{run_data_id:7}], S3_CONFIG:[{RunDataId:7}],
        PARTICLE:[], CARRIER:[],
        GENERAL_DATA:[{run_data_id:7,bench_type:14,is_deleted:0}],
        S3_CALC:[{run_data_id:7,peak_sum_num_peaks:1,peak_sum_width_id:2,peak_percent_vol_id:3,peak_sum_mean_dia_id:2,std_vol_id:1,percentile_value_id:2,
            std_ma:1,std_mn:2,std_mv:3,std_sd:4}],
        PERSPECTIVE:[{...p,run_data_id:7,percentile_id:3}],
        ARRAY_ITEM:[v,[42],[50]].flatMap((a,j)=>a.map((item_value,item_id)=>
            ({array_id:j+1,item_id,item_value}))).reverse()
    };
    const db = {getTable:name=>({getData:()=>rows[name.slice(2)]})};
    const [result] = read(db,7);
    assert.equal(result.acquired_local,"2025-01-02T11:23:45.000");
    assert.equal(result.settings.run_time_s,40);
    assert.equal(result.diagnostics.loading_factor,0.12);
    assert.deepEqual(result.detectors,{setzero_flux:[42],run_flux:[50]});
    assert.deepEqual(result.peaks,[{diameter_um:42,volume_pct:50,width:42}]);
    assert.deepEqual(result.std_volume_pct,v);
    assert.deepEqual(result.percentiles,[{pct:50,size_um:42}]);
    assert.throws(()=>read(db,8));
    rows.GENERAL_DATA[0].is_deleted=1;
    assert.deepEqual(read(db,"list"),[]);
    rows.GENERAL_DATA[0].is_deleted=0;
    rows.ARRAY_ITEM.pop();
    assert.throws(()=>read(db,7));
});

test("legacy grid checks both spans and refuses contradictory records", () => {
    const v = Array(70).fill(0);
    v[18] = 100;
    const mid = 1408 * 2 ** (-18.5/4);
    const record = {std_volume_pct:v, application:"wet", perspective:{...p,lower_edge:0.0215},
        summary_um:{MV:mid,MA:mid,MN:mid}, percentiles:[{pct:50,size_um:mid}]};
    const wet = legacyProjection(record);
    assert.equal(wet.channels.length,64);
    assert.equal(wet.status,"provisional_70");
    assert.equal(wet.channels[18].channel_pct,100);
    assert.equal(wet.channels[19].passing_pct,0);
    assert.equal(gridCheck(v,record.percentiles,record.summary_um,1).percentile_hits,0);
    assert.equal(legacyProjection({...record,application:"dry",perspective:p}).channels.length,50);
    for (const change of [{application:"dry"}, {std_volume_pct:v.toReversed()},
        {std_volume_pct:v.with(18,99).with(64,1)}, {percentiles:[]},
        {summary_um:{...record.summary_um,MA:2}}, {perspective:{...p,distribution_id:1}}])
        assert.ok(legacyProjection({...record,...change}).reason);
});

test("decode stored settings by application, preserving unknowns and inactive defaults", () => {
    const config = {FlowRate:55,UltrasonicPower:25,AutoDilute:1,InitialDrain:0,
        BenchConfig:8,DrySamplerType:1,SizeRange:0};
    const settings = app_type_id => decode({app_type_id},p,config,{filter_option:1,analysis_mode_id:14},
        {particle_shape:0,particle_transparency:0,particle_refindex:1.51},
        {carrier_name:"WATER",carrier_refl_index:1.333});
    const dry = settings(1);
    assert.equal(dry.carrier_refindex,null);
    assert.equal(dry.stored_carrier,"WATER");
    assert.equal(dry.particle_refindex,null);
    assert.equal(dry.transparency,"Absorbing");
    assert.equal(dry.filter,"Standard");
    assert.equal(dry.dry_setup.legacy_feeder,null);
    assert.equal(dry.wet_setup,undefined);
    const wet = settings(0);
    assert.equal(wet.wet_setup.flow_pct,55);
    assert.equal(wet.wet_setup.sequence.auto_dilute,true);
    assert.equal(wet.wet_setup.initial_drain,false);
    assert.equal(wet.wet_setup.deaerate,null);
    assert.equal(wet.dry_setup,undefined);
    assert.equal(settings(9).wet_setup,undefined);
});

test("report labels are scoped to the observed setup and separate from stored perspective", () => {
    const config = {BenchConfig:8,DrySamplerType:1,SizeRange:0};
    const analysis = {analysis_mode_id:14,filter_option:1,s3_deconv_gain:2};
    const g = {app_type_id:1,software_version:"12.2.0"};
    const s = decode(g,{...p,distribution_id:1},config,analysis);
    assert.equal(s.stored_distribution,"Number");
    assert.equal(s.labels_in_matching_archive_reports.feeder,"TurboSync");
    assert.equal(decode(g,p,{...config,BenchConfig:3},analysis).labels_in_matching_archive_reports,undefined);
});
