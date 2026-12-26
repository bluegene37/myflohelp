// Gene - Dec 19, 2026: False-positive-safe filter for deprecated NU, BU, and Backup uniPaaS names
use regex::Regex;
use std::sync::OnceLock;

struct UnusedMatchers {
    backup: Regex,
    not_used: Regex,
    // Gene - Dec 26, 2026: Pre-compile nu-tech scrub regex once instead of per call
    nu_tech: Regex,
    delimited_nu: Regex,
    appended_nu: Regex,
    prefix_nu: Regex,
    delimited_bu: Regex,
    appended_bu: Regex,
}

fn matchers() -> &'static UnusedMatchers {
    static MATCHERS: OnceLock<UnusedMatchers> = OnceLock::new();
    MATCHERS.get_or_init(|| UnusedMatchers {
        // Gene - Dec 26, 2026: Scope (?i:...) to bounded standalone backup word so BackUp/BACKUP stay case-sensitive
        backup: Regex::new(r"(?:(?i:(?:^|[^a-zA-Z0-9])backup(?:[^a-zA-Z0-9]|$)))|BackUp|BACKUP|[a-z0-9]Backup|Backup[A-Z0-9]|^backup[A-Z0-9]").unwrap(),
        not_used: Regex::new(r"(?i)(^|[^a-zA-Z0-9])not\s*used([^a-zA-Z0-9]|$)").unwrap(),
        nu_tech: Regex::new(r"(?i)nu-tech").unwrap(),
        // Delimited/trailing/parenthesized NU or nu (avoid Nu-tech where NU is followed by -tech)
        delimited_nu: Regex::new(r"(?i)(^|[\s_\-\(\[/])nu([\s_\-\)\]/]|$)").unwrap(),
        // Directly appended uppercase NU (e.g. Write HistoryNU, Stock PurchaseOrders(c)NU)
        appended_nu: Regex::new(r"[a-z0-9\)]NU($|[\s_\-\(\[/0-9])").unwrap(),
        // Uppercase NU prefix followed directly by an uppercase letter (e.g. NUCreate Defaults)
        prefix_nu: Regex::new(r"^NU[A-Z]").unwrap(),
        // Delimited/trailing BU (e.g. ViewJobDetails-BU, AutomateFunction(BU), Web Log In BU 08.07/2025)
        delimited_bu: Regex::new(r"(^|[\s_\-\(\[/])BU($|[\s_\-\)\]/0-9])").unwrap(),
        // Directly appended uppercase BU optionally followed by date or initials (e.g. getShiftBU, JobCostBU, PortalBUJJ, ChargesBU221102)
        appended_bu: Regex::new(r"[a-z0-9\)]BU($|[\s_\-\(\[/]|[0-9]{4,8}|[A-Z]{2,3}($|[\s_\-\(\[/0-9]))").unwrap(),
    })
}

/// Returns true when a program or subtask name represents an unused (NU), backup (BU/Backup), or "Not Used" entry.
pub fn is_unused_name(raw: &str) -> bool {
    let name = raw.trim();
    if name.is_empty() {
        return false;
    }
    let m = matchers();
    if m.backup.is_match(name) || m.not_used.is_match(name) {
        return true;
    }
    // Gene - Dec 19, 2026: Preserve vendor name Nu-tech / Nu-Tech before NU token checks
    let lower = name.to_ascii_lowercase();
    let scrubbed = lower.replace("nu-tech", "tech");
    let orig_scrubbed = m.nu_tech.replace_all(name, "tech");

    if m.delimited_nu.is_match(&scrubbed)
        || m.appended_nu.is_match(&orig_scrubbed)
        || m.prefix_nu.is_match(&orig_scrubbed)
        || m.delimited_bu.is_match(name)
        || m.appended_bu.is_match(name)
    {
        return true;
    }
    false
}

#[cfg(test)]
mod tests {
    use super::is_unused_name;

    #[test]
    fn skips_known_nu_bu_and_backup_names() {
        let skipped = [
            "Stopclock Hours NU",
            "Get Default Values NU",
            "Web Incorrect Pass Mobile nu",
            "WebReplaceLocationMap-NU",
            "AdminPayByCC(NU)",
            "CSVEscape_NU",
            "Write HistoryNU",
            "Stock PurchaseOrders(c)NU",
            "ViewRescheduleRequestListNU",
            "NUCreate Defaults",
            "ViewJobDetailsMyFloLightADM-BU",
            "AutomateFunction-PrepEmail(BU)",
            "Web Log In BU 08.07/2025",
            "Scheduling Proxy - BU150430",
            "getShiftBU",
            "JobCostBU",
            "Get Item Costs ChargesBU221102",
            "Create/Edit/View WO PortalBUJJ",
            "jobsCopyJobNoQuotesToPMBackUp",
            "ZonesBACKUP",
            "backupPCRSetup",
            "Cancel Batch (Not Used)",
            "CSV Dashboard BU20120910",
            "Launch Pad BU20121212",
            "Scheduling Proxy - Info Win BU",
            "Export-dQuoteSectionDetails-NU",
        ];
        for name in skipped {
            assert!(is_unused_name(name), "expected unused match for: {name}");
        }
    }

    #[test]
    fn preserves_normal_names_without_false_positives() {
        let kept = [
            "fixingNavigationMenu",
            "Menu",
            "Validate HIP Form Number",
            "Minute List",
            "Import Nu-tech Systems",
            "WebUpdate Work Request",
            "WebUnreadMessages",
            "Get Suburb List",
            "BulkJobDetailsExport",
            "Business Rules",
            "Button Setup",
            "Budget Report",
            "Build Report",
            "InvoiceReports",
            "Main Program",
            "UnbackuppedNotice",
        ];
        for name in kept {
            assert!(!is_unused_name(name), "unexpected false positive for: {name}");
        }
    }
}
