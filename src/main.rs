mod checks;
mod models;
mod policies;

use crate::models::Core;
use crate::policies::Policy;

use anyhow::{Context, Result};
use std::error::Error;
use std::{env, process};
use std::{fs, path::Path};

fn load(path: &Path) -> Result<Core> {
    let contents =
        fs::read_to_string(path).with_context(|| format!("failed to read {}", path.display()))?;

    serde_json::from_str(&contents).with_context(|| format!("failed to parse {}", path.display()))
}

//
// Usage: compliancecheck <data_file>
//
fn main() -> Result<(), Box<dyn Error>> {
    let data_file = match env::args().nth(1) {
        Some(arg) => arg,
        None => {
            eprintln!("Error: expected data file");
            process::exit(1);
        }
    };

    let mut core: Core = load(Path::new(&data_file))?;
    core.build_indexes()?;

    let policy = Policy::new(vec![
        checks::manager_has_no_less_than_three_employees_check,
        checks::minimum_device_version_check,
        checks::every_employee_has_a_device_check,
    ]);
    let policy_result = policy.check(core)?;

    println!("Company: {}", policy_result.company);
    println!("Policy Result: {}", policy_result.success());

    if !policy_result.success() {
        for msg in policy_result.failing_checks {
            println!("- {msg}");
        }

        for (k, v) in policy_result.check_meta_data.iter() {
            println!("{}: {}", k, v);
        }
    }

    Ok(())
}
