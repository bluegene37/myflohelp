// Gene - Dec 19, 2026: CLI entrypoint for the native Rust uniPaaS XML schema and link scanner
// Gene - Dec, 19, 2026: wire Comps.xml loader and T-SQL generator modules
mod comps;
mod datasources;
mod models;
mod output;
mod programs;
mod sql_gen;
mod unused;

use clap::Parser;
use output::{ScanOutput, ScanStats};
use std::fs::File;
use std::io::{self, BufWriter, Write};
use std::path::PathBuf;
use std::time::Instant;

#[derive(Parser, Debug)]
#[command(name = "unipaas-scanner", version, about = "Fast parallel uniPaaS XML schema and Range/Locate link scanner")]
struct Cli {
    /// Directory containing DataSources.xml, Progs.xml, ProgramHeaders.xml, Models.xml, and Prg_*.xml
    #[arg(long)]
    source: PathBuf,

    /// Output JSON file path, or '-' to write JSON to stdout
    #[arg(long, default_value = "-")]
    output: String,

    /// Include deprecated NU, BU, and Backup programs and subtasks
    #[arg(long, default_value_t = false)]
    include_unused: bool,

    /// Also scan Prg_*.xml files not listed in Progs.xml
    #[arg(long, default_value_t = false)]
    include_orphans: bool,

    // Gene - Dec, 25, 2026: cap Rayon worker threads on shared or constrained servers
    /// Max worker threads for parallel program scanning (0 = Rayon default)
    #[arg(long, default_value_t = 0)]
    jobs: usize,
}

fn main() {
    let args = Cli::parse();
    let start = Instant::now();

    if args.jobs > 0 {
        let _ = rayon::ThreadPoolBuilder::new()
            .num_threads(args.jobs)
            .build_global();
    }

    if !args.source.is_dir() {
        eprintln!("Error: source directory does not exist: {}", args.source.display());
        std::process::exit(2);
    }

    let models = models::load_models(&args.source);
    let mut ds = match datasources::load_datasources(&args.source, &models) {
        Ok(c) => c,
        Err(e) => {
            eprintln!("Error: {e}");
            std::process::exit(1);
        }
    };
    // Gene - Dec, 19, 2026: load Comps.xml external schemas and Main Program globals for SQL conversion
    comps::load_components(&args.source, &mut ds);
    let main_globals = sql_gen::load_main_program_globals(&args.source, &models);

    let (catalog, programs_listed, mut warnings) =
        programs::load_program_catalog(&args.source, args.include_orphans);
    // let agg = programs::scan_programs_parallel(&args.source, catalog, args.include_unused, &ds);
    let agg = programs::scan_programs_parallel(
        &args.source,
        catalog,
        args.include_unused,
        &ds,
        &models,
        &main_globals,
    );
    warnings.extend(agg.warnings);

    let columns_total: usize = ds.tables.iter().map(|t| t.columns.len()).sum();
    let xml_indexes_total: usize = ds.tables.iter().map(|t| t.indexes.len()).sum();
    let xml_foreign_keys_total: usize = ds.tables.iter().map(|t| t.foreign_keys.len()).sum();
    let link_usages_total: usize = agg.links.iter().map(|l| l.usages.len()).sum();
    let duration_ms = start.elapsed().as_millis() as u64;

    let payload = ScanOutput {
        scanner_version: env!("CARGO_PKG_VERSION").to_string(),
        source_dir: args.source.to_string_lossy().to_string(),
        include_unused: args.include_unused,
        include_orphans: args.include_orphans,
        duration_ms,
        stats: ScanStats {
            tables_total: ds.tables.len(),
            unnamed_placeholders_skipped: ds.unnamed_placeholders_skipped,
            columns_total,
            xml_indexes_total,
            xml_foreign_keys_total,
            programs_listed,
            programs_scanned: agg.programs_scanned,
            programs_skipped_unused: agg.programs_skipped_unused,
            subtasks_skipped_unused: agg.subtasks_skipped_unused,
            program_files_missing: agg.program_files_missing,
            links_total: agg.links.len(),
            link_usages_total,
            table_usages_total: agg.table_usages.len(),
            // Gene - Dec 19, 2026: Include extracted program-to-program call total
            program_calls_total: agg.program_calls.len(),
            // Gene - Dec, 19, 2026: count SQL-producing tasks across scanned programs
            sql_tasks_total: agg.program_tasks.iter().filter(|t| t.has_data_source).count(),
            // Gene - Dec 22, 2026: Include aggregated per-program column usage total
            column_usages_total: agg.column_usages.len(),
        },
        tables: ds.tables,
        programs: agg.programs_out,
        links: agg.links,
        table_usages: agg.table_usages,
        program_calls: agg.program_calls,
        program_tasks: agg.program_tasks,
        // Gene - Dec 22, 2026: Emit per-program column usages in scanner snapshot
        column_usages: agg.column_usages,
        warnings,
    };

    let res: Result<(), String> = if args.output == "-" {
        let stdout = io::stdout();
        let mut writer = BufWriter::new(stdout.lock());
        serde_json::to_writer(&mut writer, &payload)
            .map_err(|e| format!("Failed writing JSON to stdout: {e}"))
            .and_then(|_| writer.flush().map_err(|e| format!("Flush error: {e}")))
    } else {
        File::create(&args.output)
            .map_err(|e| format!("Failed creating output file {}: {e}", args.output))
            .and_then(|f| {
                let mut writer = BufWriter::new(f);
                serde_json::to_writer(&mut writer, &payload)
                    .map_err(|e| format!("Failed writing JSON: {e}"))
                    .and_then(|_| writer.flush().map_err(|e| format!("Flush error: {e}")))
            })
    };

    if let Err(e) = res {
        eprintln!("Error: {e}");
        std::process::exit(1);
    }
}
