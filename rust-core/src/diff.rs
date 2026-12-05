use rust_decimal::Decimal;
use rust_decimal_macros::dec;
use serde::{Deserialize, Serialize};
use std::collections::HashMap;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct RevisionLine {
    pub item_code: String,
    pub description: String,
    pub quantity: Decimal,
    pub unit: String,
    pub unit_rate: Decimal,
    pub landed_cost: Decimal,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ClarificationInput {
    pub id: String,
    pub item_code: String,
    pub question: String,
    pub answer: Option<String>,
    pub resolved_in_v2: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum DiffChangeKind {
    Added,
    Removed,
    PriceChanged,
    QuantityChanged,
    PriceAndQuantityChanged,
    Unchanged,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct LineDiff {
    pub item_code: String,
    pub change_kind: DiffChangeKind,
    pub v1_landed_cost: Option<Decimal>,
    pub v2_landed_cost: Option<Decimal>,
    pub landed_cost_delta: Decimal,
    pub rate_delta: Option<Decimal>,
    pub quantity_delta: Option<Decimal>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ClarificationResolution {
    pub id: String,
    pub item_code: String,
    pub status: String,
    pub answer: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct RevisionDiffReport {
    pub vendor_id: String,
    pub v1_total: Decimal,
    pub v2_total: Decimal,
    pub total_delta: Decimal,
    pub lines: Vec<LineDiff>,
    pub clarifications: Vec<ClarificationResolution>,
}

/// Computes the v1 -> v2 quote revision delta and resolves clarifications.
pub fn compute_revision_diff(
    vendor_id: &str,
    v1_lines: &[RevisionLine],
    v2_lines: &[RevisionLine],
    clarifications: &[ClarificationInput],
) -> RevisionDiffReport {
    let v1_map: HashMap<&str, &RevisionLine> =
        v1_lines.iter().map(|l| (l.item_code.as_str(), l)).collect();
    let v2_map: HashMap<&str, &RevisionLine> =
        v2_lines.iter().map(|l| (l.item_code.as_str(), l)).collect();

    let mut diffs = Vec::new();

    for v1 in v1_lines {
        match v2_map.get(v1.item_code.as_str()) {
            Some(v2) => {
                let rate_delta = v2.unit_rate - v1.unit_rate;
                let qty_delta = v2.quantity - v1.quantity;
                let cost_delta = v2.landed_cost - v1.landed_cost;

                let change_kind = match (rate_delta != dec!(0), qty_delta != dec!(0)) {
                    (true, true) => DiffChangeKind::PriceAndQuantityChanged,
                    (true, false) => DiffChangeKind::PriceChanged,
                    (false, true) => DiffChangeKind::QuantityChanged,
                    (false, false) => DiffChangeKind::Unchanged,
                };

                diffs.push(LineDiff {
                    item_code: v1.item_code.clone(),
                    change_kind,
                    v1_landed_cost: Some(v1.landed_cost),
                    v2_landed_cost: Some(v2.landed_cost),
                    landed_cost_delta: cost_delta,
                    rate_delta: Some(rate_delta),
                    quantity_delta: Some(qty_delta),
                });
            }
            None => {
                diffs.push(LineDiff {
                    item_code: v1.item_code.clone(),
                    change_kind: DiffChangeKind::Removed,
                    v1_landed_cost: Some(v1.landed_cost),
                    v2_landed_cost: None,
                    landed_cost_delta: -v1.landed_cost,
                    rate_delta: None,
                    quantity_delta: None,
                });
            }
        }
    }

    for v2 in v2_lines {
        if !v1_map.contains_key(v2.item_code.as_str()) {
            diffs.push(LineDiff {
                item_code: v2.item_code.clone(),
                change_kind: DiffChangeKind::Added,
                v1_landed_cost: None,
                v2_landed_cost: Some(v2.landed_cost),
                landed_cost_delta: v2.landed_cost,
                rate_delta: None,
                quantity_delta: None,
            });
        }
    }

    let v1_total: Decimal = v1_lines.iter().map(|l| l.landed_cost).sum();
    let v2_total: Decimal = v2_lines.iter().map(|l| l.landed_cost).sum();

    let resolved_clarifications = clarifications
        .iter()
        .map(|c| {
            let status = if c.resolved_in_v2 || c.answer.is_some() {
                "resolved"
            } else {
                "open"
            };
            ClarificationResolution {
                id: c.id.clone(),
                item_code: c.item_code.clone(),
                status: status.to_string(),
                answer: c.answer.clone(),
            }
        })
        .collect();

    RevisionDiffReport {
        vendor_id: vendor_id.to_string(),
        v1_total,
        v2_total,
        total_delta: v2_total - v1_total,
        lines: diffs,
        clarifications: resolved_clarifications,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_v1_to_v2_diff_and_clarification() {
        let v1 = vec![RevisionLine {
            item_code: "STL-01".to_string(),
            description: "TMT Steel".to_string(),
            quantity: dec!(10),
            unit: "MT".to_string(),
            unit_rate: dec!(60000),
            landed_cost: dec!(708000),
        }];

        let v2 = vec![
            RevisionLine {
                item_code: "STL-01".to_string(),
                description: "TMT Steel".to_string(),
                quantity: dec!(10),
                unit: "MT".to_string(),
                unit_rate: dec!(58500),
                landed_cost: dec!(690300),
            },
            RevisionLine {
                item_code: "FRT-01".to_string(),
                description: "Unloading".to_string(),
                quantity: dec!(1),
                unit: "nos".to_string(),
                unit_rate: dec!(5000),
                landed_cost: dec!(5900),
            },
        ];

        let clarifications = vec![ClarificationInput {
            id: "clr-1".to_string(),
            item_code: "STL-01".to_string(),
            question: "Confirm revised TMT rate".to_string(),
            answer: Some("Reduced to 58,500/MT in v2".to_string()),
            resolved_in_v2: true,
        }];

        let report = compute_revision_diff("vendor-a", &v1, &v2, &clarifications);
        assert_eq!(report.v1_total, dec!(708000));
        assert_eq!(report.v2_total, dec!(696200));
        assert_eq!(report.total_delta, dec!(-11800));
        assert_eq!(report.lines.len(), 2);
        assert_eq!(report.lines[0].change_kind, DiffChangeKind::PriceChanged);
        assert_eq!(report.lines[1].change_kind, DiffChangeKind::Added);
        assert_eq!(report.clarifications[0].status, "resolved");
    }
}
