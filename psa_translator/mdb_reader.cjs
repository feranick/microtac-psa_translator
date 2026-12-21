// Read-only offline FLEX archive reader. See docs/mdb.md.
const fs = require("node:fs");
const { createHash } = require("node:crypto");

// Rounded FLEX labels, not idealized powers of two.
const sizes = [1408,1184,995.6,837.2,704,592,497.8,418.6,352,296,248.9,209.3,
    176,148,124.5,104.7,88,74,62.23,52.33,44,37,31.11,26.16,22,18.5,15.56,
    13.08,11,9.25,7.78,6.54,5.5,4.62,3.89,3.27,2.75,2.312,1.945,1.635,
    1.375,1.156,0.972,0.818,0.688,0.578,0.486,0.409,0.344,0.289];

// Test a candidate grid against the database's own percentile and moment
// calculations. These are internal consistency checks, not a paired export.
function gridCheck(values, percentiles, summary, shift = 0) {
    const edge = i => 1408 * 2 ** (-(i + shift) / 4);
    const hits = percentiles.filter(({pct,size_um}) => {
        let passing = 100;
        for (const [i,volume] of values.entries()) {
            if (volume > 0 && passing + 1e-8 >= pct && passing-volume <= pct + 1e-8 &&
                size_um >= edge(i+1)*0.998 && size_um <= edge(i)*1.002) return true;
            passing -= volume;
        }
        return false;
    }).length;
    const moment = k => values.reduce((m,v,i) => m + v/100 * edge(i+0.5)**k, 0);
    const estimates = {MV:moment(1), MA:1/moment(-1), MN:moment(-2)/moment(-3)};
    const errors = Object.entries(estimates).map(([key,value]) => Math.abs(value/summary[key]-1)*100);
    return {percentile_hits:hits, percentile_count:percentiles.length,
            max_mean_error_pct:Math.max(...errors)};
}

function legacyProjection(result) {
    const {std_volume_pct:v, perspective:p, application, percentiles, summary_um} = result;
    const count = application === "wet" && p.lower_edge === 0.0215 ? 64 :
                  application === "dry" && p.lower_edge === 0.243 ? 50 : 0;
    if (!count || p.upper_edge !== 1408 || p.progression_id !== 0 ||
        p.distribution_id !== 0 || p.pass_retain_option !== 0)
        return {reason:"Unsupported legacy perspective"};
    if (v.some(x => !Number.isFinite(x) || x < 0) ||
        Math.abs(v.reduce((a,b) => a+b,0)-100) > 0.001 || v.slice(count).some(x => x !== 0))
        return {reason:"Invalid legacy total or nonzero tail"};
    if (!["MV","MA","MN"].every(k => Number.isFinite(summary_um[k]) && summary_um[k] > 0))
        return {reason:"Missing legacy means"};
    const check = gridCheck(v,percentiles,summary_um);
    if (!percentiles.length || check.percentile_hits !== percentiles.length || check.max_mean_error_pct > 1)
        return {reason:"Legacy grid disagrees with stored values", check};
    let remaining = 100;
    const channels = v.slice(0,count).map((channel_pct,i) => {
        const passing_pct = +remaining.toFixed(10);
        remaining -= channel_pct;
        return {size_um:1408 * 2 ** (-i/4), channel_pct, passing_pct};
    });
    return {status:"provisional_70", size_basis:"Nominal upper edges, not exported labels",
            inferred_count:count, last_nonzero_index:v.findLastIndex(x => x > 0), check, channels};
}

function project(values, perspective) {
    const p = perspective;
    if (p.distribution_id !== 0 || p.progression_id !== 0 || p.pass_retain_option !== 0 ||
        p.upper_edge !== 1408 || p.lower_edge !== 0.243)
        return {reason: "Unsupported display perspective"};
    if (values.length !== 72 || Array.from(values).some(x => !Number.isFinite(x) || x < 0) ||
        Math.abs(values.reduce((a,b) => a+b, 0) - 100) > 0.001)
        throw Error("Invalid standard volume array");
    if (values.slice(50).some(x => x !== 0)) return {reason: "Nonzero volume outside display range"};
    const units = values.slice(0,50).map(x => Math.round(x * 100));
    const max = Math.max(...units);
    const correction = 10000 - units.reduce((a,b) => a+b, 0);
    if (correction && units.indexOf(max) !== units.lastIndexOf(max))
        return {reason: "Ambiguous largest channel"};
    units[units.indexOf(max)] += correction;
    let remaining = 10000;
    const channels = sizes.map((size_um,i) => {
        const passing_pct = remaining / 100;
        remaining -= units[i];
        return {size_um, channel_pct: units[i]/100, passing_pct};
    });
    return {status: "reconstructed",
            correction_pct: correction/100, channels};
}

// FLEX 12 SW0007 pp. 208–214, 381–383. Unknown codes stay unknown.
// Inactive defaults are present even when that accessory was not used.
function label(code, names) {
    return Number.isInteger(code) ? names[code] ?? null : null;
}

function decode(g, p, c, a, particle, carrier) {
    const flag = value => label(value, [false, true]);
    const wet = g.app_type_id === 0;
    const dry = g.app_type_id === 1;
    const settings = {
        application_id: g.app_type_id,
        user_modified: flag(g.user_modified_setup),
        size_range: label(c.SizeRange, ["Low", "High", "Broad"]),
        stored_distribution: label(p.distribution_id, ["Volume", "Number", "Area", "Intensity"]),
        progression: label(p.progression_id, ["Standard", "8Root", "4Root", "2Root", "Tyler", "US"]),
        residuals_enabled: flag(p.residuals_flag),
        filter: label(a.filter_option, ["None", "Standard", "Broad"]),
        analysis_gain: a.s3_deconv_gain,
        analysis_family: ({14:"S3000", 4:"X100", 6:"SRA150", 2:"FRA9200"})[a.analysis_mode_id] ?? null,
        shape_code: particle?.particle_shape,
        shape: label(particle?.particle_shape, ["Irregular", "Spherical"]),
        transparency_code: particle?.particle_transparency,
        transparency: label(particle?.particle_transparency, ["Absorbing", "Transparent", "Reflecting", "Custom"]),
        stored_carrier: carrier?.carrier_name,
        stored_carrier_refindex: carrier?.carrier_refl_index,
        stored_particle_refindex: particle?.particle_refindex,
        carrier_refindex: wet ? carrier?.carrier_refl_index : null,
        particle_refindex: [1,3].includes(particle?.particle_transparency) ? particle.particle_refindex : null,
        s3_raw: Object.fromEntries(Object.entries(c).filter(([key]) => key !== "RunDataId"))
    };
    // Report cross-check for this particular Sync setup. This is a
    // cohort observation, not a universal decoder for the feeder code.
    if (dry && g.software_version === "12.2.0" && c.BenchConfig === 8 &&
        c.DrySamplerType === 1 && c.SizeRange === 0 && a.analysis_mode_id === 14 &&
        a.filter_option === 1 && a.s3_deconv_gain === 2) {
        settings.labels_in_matching_archive_reports = {
            feeder:"TurboSync", medium:"AIR", analysis_mode:"2R", analysis_gain:"Default(2)"
        };
    }
    if (wet) settings.wet_setup = {
        rinses:c.NumRinses, flow_pct:c.FlowRate, ultrasonic_power_w:c.UltrasonicPower,
        ultrasonic_time_s:c.UltrasonicTime, initial_drain:flag(c.InitialDrain),
        deaerate:flag(c.Deaerate), deaeration_cycles:c.DeaerateCycles,
        sequence:{cycles:c.AutoSeqCycles, perform_setzero:flag(c.PerformSetZero),
            continue_until_valid:flag(c.ContinueUntilValid), auto_dilute:flag(c.AutoDilute),
            pause_after_loading:flag(c.PauseAfter), pre_run_circulation_s:c.PreRunCircTime,
            ultrasonic_option_code:c.UltraOption}
    };
    // The appendix feeder codes predate the Sync report labels. Never derive
    // a Sync accessory name or pressure from the legacy code or stored percent.
    if (dry) settings.dry_setup = {
        feeder_code:c.DrySamplerType,
        legacy_feeder:c.BenchConfig === 3 ? label(c.DrySamplerType, ["None","Vibratory","Linear"]) : null,
        dispersion_pct:c.dispersion_pct, suction_pct:c.suction_pct
    };
    return settings;
}

function read(db, selector) {
    const table = name => db.getTable("R_" + name).getData();
    function index(name) {
        const result = new Map();
        for (const row of table(name)) {
            if (result.has(row.run_data_id ?? row.RunDataId)) throw Error("Duplicate run in " + name);
            result.set(row.run_data_id ?? row.RunDataId,row);
        }
        return result;
    }
    const general = index("GENERAL_DATA"), perspectives = index("PERSPECTIVE");
    const collected = index("S3_COLLECT");
    const ids = index("IDENTIFIERS"), security = index("SECURITY");
    const timing = index("TIMING"), config = index("S3_CONFIG");
    const particles = index("PARTICLE"), carriers = index("CARRIER"), analysis = index("ANALYSIS");
    const arrays = new Map();
    for (const {array_id,item_id,item_value} of table("ARRAY_ITEM")) {
        if (!arrays.has(array_id)) arrays.set(array_id,new Map());
        const items = arrays.get(array_id);
        if (items.has(item_id)) throw Error("Duplicate array index");
        items.set(item_id,item_value);
    }
    function vector(id) {
        const items = arrays.get(id);
        if (!items?.size) throw Error("Missing array");
        return Array.from({length:items.size}, (_,i) => {
            const value = items.get(i);
            if (!Number.isFinite(value)) throw Error("Missing or invalid array item");
            return value;
        });
    }
    const results = [];
    for (const [id,r] of index("S3_CALC")) {
        if (typeof selector === "number" && id !== selector) continue;
        const g = general.get(id), p = perspectives.get(id);
        if (!g || !p) throw Error("Missing run metadata");
        if (g.is_deleted !== 0 || g.bench_type !== 14) continue;
        const values = vector(r.std_vol_id);
        const summary_um = {MV:r.std_mv, MA:r.std_ma, MN:r.std_mn, SD:r.std_sd};
        if (!Object.values(summary_um).every(Number.isFinite)) throw Error("Invalid summary");
        const result = {run_data_id:id, measure_num:g.measure_num, run_number:g.run_number,
            is_average:Boolean(g.is_average), summary_um, array_length:values.length,
            perspective:{upper_edge:p.upper_edge, lower_edge:p.lower_edge, distribution_id:p.distribution_id,
                         progression_id:p.progression_id, pass_retain_option:p.pass_retain_option}};
        const labels = ids.get(id), date = security.get(id)?.acquire_date;
        if (!labels) throw Error("Missing identifiers");
        // Jet dates have no zone. mdb-reader encodes the wall clock as UTC internally.
        Object.assign(result, {
            acquired_local: date instanceof Date ? date.toISOString().slice(0,23) : null,
            title:labels.title, sample_id_1:labels.sample1, sample_id_2:labels.sample2,
            saved_sop:g.meas_setup_name, user_modified:g.user_modified_setup,
            particle:particles.get(id)?.particle_name,
            application:label(g.app_type_id, ["wet","dry"]),
            carrier:g.app_type_id === 0 ? carriers.get(id)?.carrier_name : null
        });
        if (selector !== "list") {
            const t = timing.get(id), c = config.get(id), a = analysis.get(id);
            if (!t || !c || !a) throw Error("Missing measurement settings");
            result.settings = {
                run_time_s:t.run_time, setzero_time_s:t.setzero_time, number_of_runs:t.number_of_runs,
                multirun_delay_raw:t.multirun_delay_time, software_version:g.software_version,
                modified_setup_name:g.modified_setup_name, analysis_mode_id:a.analysis_mode_id,
                filter_option:a.filter_option, resolution:a.resolution, sensitivity:a.sensitivity,
                ...decode(g,p,c,a,particles.get(id),carriers.get(id))
            };
            const diam = vector(r.peak_sum_mean_dia_id), vol = vector(r.peak_percent_vol_id);
            const widths = vector(r.peak_sum_width_id), n = r.peak_sum_num_peaks;
            if (!Number.isInteger(n) || n < 0 || n > Math.min(diam.length,vol.length,widths.length))
                throw Error("Invalid peak count");
            result.peaks = Array.from({length:n}, (_,i) => ({
                diameter_um:diam[i], volume_pct:vol[i], width:widths[i]
            }));
            if (result.peaks.some(x => x.diameter_um <= 0 || x.width < 0 ||
                x.volume_pct < 0 || x.volume_pct > 100)) throw Error("Invalid peak values");
            const signals = collected.get(id), zero = security.get(id)?.setzero_date;
            if (signals) {
                result.diagnostics = {
                    setzero_local:zero instanceof Date ? zero.toISOString().slice(0,23) : null,
                    transmission:signals.transmission, loading_factor:signals.dv,
                    rms_residual_fraction:r.normal_calc_error, cs:r.std_cs, bench_status:r.bench_status,
                    laser_power_levels:[signals.laser_power_level_1,signals.laser_power_level_2,signals.laser_power_level_3],
                    measurement_cbm:signals.meas_cbm, setzero_cbm:signals.setz_laser1_power,
                    setzero_laser1_level:signals.setz_laser1_pwr
                };
                if (arrays.has(signals.background_flux_id) && arrays.has(signals.flux_id))
                    result.detectors = {setzero_flux:vector(signals.background_flux_id), run_flux:vector(signals.flux_id)};
            }
            result.std_volume_pct = values;
            const levels = vector(p.percentile_id), diameters = vector(r.percentile_value_id);
            if (levels.length !== diameters.length) throw Error("Unequal percentile arrays");
            result.percentiles = levels.map((pct,i) => ({pct,size_um:diameters[i]}));
            result.display = values.length === 70 ? legacyProjection(result) : project(values,p);
        }
        results.push(result);
    }
    if (typeof selector === "number" && !results.length) throw Error("No eligible run with that ID");
    return results;
}

function main() {
    const [file,key] = process.argv.slice(2);
    if (process.argv.length !== 4 || (file !== "-" && !/\.mdb$/i.test(file)) || !/^(list|all|\d+)$/.test(key))
        throw Error("Usage: node tools/mdb_result.cjs FILE.MDB list|all|RUN_DATA_ID");
    const MDBReader = require("mdb-reader").default;
    const bytes = fs.readFileSync(file === "-" ? 0 : file);
    const results = read(new MDBReader(bytes), /^\d+$/.test(key) ? Number(key) : key);
    console.log(JSON.stringify({sha256:createHash("sha256").update(bytes).digest("hex"),results}));
}
if (require.main === module) main();
module.exports = {project,read,main,decode,legacyProjection,gridCheck};
