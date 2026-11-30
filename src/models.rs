use anyhow::{Context, Result, bail};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use std::fmt;

#[derive(Debug, Serialize, Deserialize)]
#[serde(transparent)]
pub struct Table<T> {
    items: Vec<T>,

    #[serde(skip)]
    indexes: BTreeMap<&'static str, Index>,
}

impl<T> Table<T> {
    pub fn add_index(&mut self, name: &'static str, key: impl Fn(&T) -> Option<&str>) {
        let mut index = Index::default();
        for (i, item) in self.items.iter().enumerate() {
            if let Some(k) = key(item) {
                _ = index.insert(k, i);
            }
        }
        self.indexes.insert(name, index);
    }

    pub fn search(&self, index: &str, id: &str) -> Option<Vec<&T>> {
        let position = self.indexes.get(index)?.filter(id)?;
        Some(position.iter().map(|&i| &self.items[i]).collect())
    }
}

// keys `core.employees.iter()` etc. working
impl<T> std::ops::Deref for Table<T> {
    type Target = [T];
    fn deref(&self) -> &[T] {
        &self.items
    }
}

#[derive(Debug, Default)]
pub struct Index {
    index: BTreeMap<String, Vec<usize>>,
}

impl Index {
    pub fn insert(&mut self, key: &str, value: usize) -> Result<()> {
        self.index.entry(key.to_string()).or_default().push(value);

        Ok(())
    }

    pub fn filter(&self, key: &str) -> Option<&Vec<usize>> {
        self.index.get(key)
    }
}

#[derive(Debug, Serialize, Deserialize)]
pub struct Core {
    pub company: Company,
    pub employees: Table<Employee>,
    pub devices: Table<Device>,
}

impl Core {
    pub const EMPLOYEE_ID: &str = "employee_id";
    pub const BY_MANAGER: &str = "manager_id";
    pub const DEVICE_ID: &str = "device_id";
    pub const BY_EMPLOYEE: &str = "device_by_employee_id";

    pub fn build_indexes(&mut self) -> Result<()> {
        self.employees
            .add_index(Self::EMPLOYEE_ID, |e| Some(e.id.as_str()));
        self.employees
            .add_index(Self::BY_MANAGER, |e| e.manager_id.as_deref());

        self.devices
            .add_index(Self::DEVICE_ID, |d| Some(d.id.as_str()));
        self.devices
            .add_index(Self::BY_EMPLOYEE, |d| Some(d.employee_id.as_str()));

        Ok(())
    }
}

#[derive(Debug, Serialize, Deserialize)]
pub struct Company {
    pub id: String,
    pub name: String,
}

#[derive(Debug, Serialize, Deserialize, Clone)]
pub struct Employee {
    pub id: String,
    pub name: String,
    pub employee_type: String,
    pub manager_id: Option<String>,
}

#[derive(Debug, Serialize, Deserialize, Clone)]
pub struct Device {
    pub id: String,
    pub employee_id: String,
    pub operating_system: String,
    pub version: String,
}

#[derive(Debug, Default, Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
pub struct Version {
    pub major: u32,
    pub minor: u32,
    pub patch: u32,
}

impl Version {
    pub const fn new(major: u32, minor: u32, patch: u32) -> Self {
        Self {
            major,
            minor,
            patch,
        }
    }

    pub fn parse(value: &str) -> Result<Self> {
        let mut parts = value.trim().split('.');
        let mut next = |name: &str| -> Result<u32> {
            match parts.next() {
                None => Ok(0),
                Some(p) => p.parse().with_context(|| {
                    format!("invalid {name} component {p:?} in version {value:?}")
                }),
            }
        };

        let version = Self {
            major: next("major")?,
            minor: next("minor")?,
            patch: next("patch")?,
        };

        if parts.next().is_some() {
            bail!("version {value:?} has more than three components");
        }

        Ok(version)
    }
}

impl fmt::Display for Version {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{}.{}.{}", self.major, self.minor, self.patch)
    }
}
