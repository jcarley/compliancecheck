use crate::models::{Core, Version};
use crate::policies::PolicyResult;

use anyhow::Result;
use std::time;

pub fn manager_has_no_less_than_three_employees_check(
    core: &Core,
    result: &mut PolicyResult,
) -> Result<()> {
    let start = time::Instant::now();

    for manager in core
        .employees
        .iter()
        .filter(|e| e.employee_type.eq_ignore_ascii_case("manager"))
    {
        let reports = core
            .employees
            .search(Core::BY_MANAGER, &manager.id)
            .map_or(0, |v| v.len());

        if reports < 3 {
            result.failing_checks.push(format!(
                "manager {} has {} employees, expected at least 3",
                manager.name, reports
            ));
        }
    }

    let finish = time::Instant::now();
    let elapsed = finish.duration_since(start);

    result.check_meta_data.insert(
        "manager_has_no_less_than_three_employees_check".to_string(),
        format!("{}ms", elapsed.as_millis()),
    );

    Ok(())
}

pub fn every_employee_has_a_device_check(core: &Core, result: &mut PolicyResult) -> Result<()> {
    let start = time::Instant::now();

    for employee in core.employees.iter() {
        let devices = core
            .devices
            .search(Core::BY_EMPLOYEE, &employee.id)
            .map_or(0, |v| v.len());

        if devices == 0 {
            result.failing_checks.push(format!(
                "employee {} is not assigned a device",
                employee.name
            ));
        }
    }

    let finish = time::Instant::now();
    let elapsed = finish.duration_since(start);

    result.check_meta_data.insert(
        "every_employee_has_a_device_check".to_string(),
        format!("{}ms", elapsed.as_millis()),
    );

    Ok(())
}

const MINIMUM_MACOS_VERSION: Version = Version::new(11, 5, 0);

pub fn minimum_device_version_check(core: &Core, result: &mut PolicyResult) -> Result<()> {
    let start = time::Instant::now();

    for device in core.devices.iter() {
        match core
            .employees
            .search(Core::EMPLOYEE_ID, &device.employee_id)
            .and_then(|v| v.first().copied())
        {
            Some(e) => {
                if !device.operating_system.eq_ignore_ascii_case("macos") {
                    continue;
                }

                match Version::parse(&device.version) {
                    Ok(version) if version < MINIMUM_MACOS_VERSION => {
                        result.failing_checks.push(format!(
                            "device {} for employee {} runs macOS {version}, minimum is {MINIMUM_MACOS_VERSION}",
                            device.id, e.name
                        ));
                    }
                    Ok(_) => {}
                    Err(error) => {
                        result.failing_checks.push(format!(
                            "device {} for employee {} has an unreadable version: {error:#}",
                            device.id, e.name
                        ));
                    }
                }
            }
            None => {
                result.failing_checks.push(format!(
                    "device {} is not assigned to an employee",
                    device.id
                ));
            }
        };
    }

    let finish = time::Instant::now();
    let elapsed = finish.duration_since(start);

    result.check_meta_data.insert(
        "minimum_device_version_check".to_string(),
        format!("{}ms", elapsed.as_millis()),
    );
    Ok(())
}
