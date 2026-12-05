use rust_decimal::Decimal;
use rust_decimal_macros::dec;
use serde::{Deserialize, Serialize};
use thiserror::Error;

#[derive(Debug, Error)]
pub enum LevelerError {
    #[error("incompatible unit conversion from {from} to {to}")]
    IncompatibleUnits { from: String, to: String },
    #[error("missing required numeric field: {0}")]
    MissingField(String),
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "SCREAMING_SNAKE_CASE")]
pub enum GateStatus {
    Verified,
    NormalizedWithAssumption,
    WarningExclusionOrDeviation,
    NeedsHumanReview,
    MissingEvidence,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct QuoteLineInput {
    pub item_code: String,
    pub description: String,
    pub quantity: Option<Decimal>,
    pub unit: String,
    pub target_unit: String,
    pub unit_rate: Option<Decimal>,
    pub quoted_line_total: Option<Decimal>,
    pub gst_rate_pct: Option<Decimal>,
    pub freight_amount: Option<Decimal>,
    pub has_exclusion_or_deviation: bool,
    pub has_evidence: bool,
    pub assumption_note: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct LeveledLineResult {
    pub item_code: String,
    pub normalized_quantity: Option<Decimal>,
    pub target_unit: String,
    pub normalized_unit_rate: Option<Decimal>,
    pub base_amount: Option<Decimal>,
    pub gst_amount: Option<Decimal>,
    pub freight_amount: Decimal,
    pub landed_cost: Option<Decimal>,
    pub arithmetic_mismatch: bool,
    pub arithmetic_delta: Option<Decimal>,
    pub status: GateStatus,
    pub reasons: Vec<String>,
}

/// Exact fixed-point unit conversion factor `from -> to`.
/// Returns `Ok(factor)` such that `qty_in_to = qty_in_from * factor`.
pub fn unit_conversion_factor(from: &str, to: &str) -> Result<Decimal, LevelerError> {
    let f = from.trim().to_ascii_lowercase();
    let t = to.trim().to_ascii_lowercase();

    if f == t {
        return Ok(dec!(1));
    }

    match (f.as_str(), t.as_str()) {
        // Mass: MT <-> kg
        ("mt" | "ton" | "tonne" | "tonnes", "kg") => Ok(dec!(1000)),
        ("kg", "mt" | "ton" | "tonne" | "tonnes") => Ok(dec!(0.001)),
        // Length: m <-> ft, mm <-> m
        ("m" | "meter" | "meters", "ft" | "feet") => Ok(dec!(3.280839895013123)),
        ("ft" | "feet", "m" | "meter" | "meters") => Ok(dec!(0.3048)),
        ("mm", "m" | "meter" | "meters") => Ok(dec!(0.001)),
        ("m" | "meter" | "meters", "mm") => Ok(dec!(1000)),
        // Area: sqm <-> sqft
        ("sqm" | "m2", "sqft" | "ft2") => Ok(dec!(10.763910416709722)),
        ("sqft" | "ft2", "sqm" | "m2") => Ok(dec!(0.09290304)),
        // Count aliases
        ("nos" | "no" | "pcs" | "ea" | "unit", "nos" | "no" | "pcs" | "ea" | "unit") => Ok(dec!(1)),
        _ => Err(LevelerError::IncompatibleUnits {
            from: from.to_string(),
            to: to.to_string(),
        }),
    }
}

/// Levels a single quote line into target units, computes GST + freight landed cost,
/// audits `quantity * unit_rate` against `quoted_line_total`, and applies refuse-to-guess gates.
pub fn level_quote_line(input: &QuoteLineInput) -> LeveledLineResult {
    let mut reasons = Vec::new();

    if !input.has_evidence {
        reasons.push("missing supporting evidence for quoted line".to_string());
        return LeveledLineResult {
            item_code: input.item_code.clone(),
            normalized_quantity: None,
            target_unit: input.target_unit.clone(),
            normalized_unit_rate: None,
            base_amount: None,
            gst_amount: None,
            freight_amount: input.freight_amount.unwrap_or(dec!(0)),
            landed_cost: None,
            arithmetic_mismatch: false,
            arithmetic_delta: None,
            status: GateStatus::MissingEvidence,
            reasons,
        };
    }

    let (qty, rate) = match (input.quantity, input.unit_rate) {
        (Some(q), Some(r)) => (q, r),
        _ => {
            reasons.push("missing quantity or unit_rate".to_string());
            return LeveledLineResult {
                item_code: input.item_code.clone(),
                normalized_quantity: None,
                target_unit: input.target_unit.clone(),
                normalized_unit_rate: None,
                base_amount: None,
                gst_amount: None,
                freight_amount: input.freight_amount.unwrap_or(dec!(0)),
                landed_cost: None,
                arithmetic_mismatch: false,
                arithmetic_delta: None,
                status: GateStatus::NeedsHumanReview,
                reasons,
            };
        }
    };

    let factor = match unit_conversion_factor(&input.unit, &input.target_unit) {
        Ok(f) => f,
        Err(e) => {
            reasons.push(e.to_string());
            return LeveledLineResult {
                item_code: input.item_code.clone(),
                normalized_quantity: None,
                target_unit: input.target_unit.clone(),
                normalized_unit_rate: None,
                base_amount: None,
                gst_amount: None,
                freight_amount: input.freight_amount.unwrap_or(dec!(0)),
                landed_cost: None,
                arithmetic_mismatch: false,
                arithmetic_delta: None,
                status: GateStatus::NeedsHumanReview,
                reasons,
            };
        }
    };

    let normalized_quantity = (qty * factor).round_dp(4);
    let normalized_unit_rate = (rate / factor).round_dp(4);
    let computed_base = (qty * rate).round_dp(2);

    // Arithmetic audit against vendor's quoted_line_total (tolerance 0.05)
    let (arithmetic_mismatch, arithmetic_delta) = match input.quoted_line_total {
        Some(quoted) => {
            let delta = (computed_base - quoted).abs();
            if delta > dec!(0.05) {
                reasons.push(format!(
                    "arithmetic mismatch: qty*rate={computed_base} vs quoted={quoted} (delta={delta})"
                ));
                (true, Some(delta))
            } else {
                (false, Some(delta))
            }
        }
        None => (false, None),
    };

    let gst_pct = input.gst_rate_pct.unwrap_or(dec!(0));
    let gst_amount = (computed_base * gst_pct / dec!(100)).round_dp(2);
    let freight_amount = input.freight_amount.unwrap_or(dec!(0)).round_dp(2);
    let landed_cost = (computed_base + gst_amount + freight_amount).round_dp(2);

    let status = if arithmetic_mismatch {
        GateStatus::NeedsHumanReview
    } else if input.has_exclusion_or_deviation {
        reasons.push("vendor quote contains exclusion or technical deviation".to_string());
        GateStatus::WarningExclusionOrDeviation
    } else if let Some(note) = &input.assumption_note {
        reasons.push(format!("normalized with assumption: {note}"));
        GateStatus::NormalizedWithAssumption
    } else {
        GateStatus::Verified
    };

    LeveledLineResult {
        item_code: input.item_code.clone(),
        normalized_quantity: Some(normalized_quantity),
        target_unit: input.target_unit.clone(),
        normalized_unit_rate: Some(normalized_unit_rate),
        base_amount: Some(computed_base),
        gst_amount: Some(gst_amount),
        freight_amount,
        landed_cost: Some(landed_cost),
        arithmetic_mismatch,
        arithmetic_delta,
        status,
        reasons,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_mt_to_kg_and_landed_cost() {
        let input = QuoteLineInput {
            item_code: "STL-01".to_string(),
            description: "TMT Steel".to_string(),
            quantity: Some(dec!(2.5)),
            unit: "MT".to_string(),
            target_unit: "kg".to_string(),
            unit_rate: Some(dec!(60000)),
            quoted_line_total: Some(dec!(150000)),
            gst_rate_pct: Some(dec!(18)),
            freight_amount: Some(dec!(5000)),
            has_exclusion_or_deviation: false,
            has_evidence: true,
            assumption_note: None,
        };

        let res = level_quote_line(&input);
        assert_eq!(res.status, GateStatus::Verified);
        assert_eq!(res.normalized_quantity, Some(dec!(2500.0000)));
        assert_eq!(res.normalized_unit_rate, Some(dec!(60.0000)));
        assert_eq!(res.base_amount, Some(dec!(150000.00)));
        assert_eq!(res.gst_amount, Some(dec!(27000.00)));
        assert_eq!(res.landed_cost, Some(dec!(182000.00)));
        assert!(!res.arithmetic_mismatch);
    }

    #[test]
    fn test_arithmetic_mismatch_triggers_human_review() {
        let input = QuoteLineInput {
            item_code: "CEM-02".to_string(),
            description: "OPC 53 Cement".to_string(),
            quantity: Some(dec!(100)),
            unit: "nos".to_string(),
            target_unit: "nos".to_string(),
            unit_rate: Some(dec!(350)),
            quoted_line_total: Some(dec!(36500)),
            gst_rate_pct: Some(dec!(28)),
            freight_amount: None,
            has_exclusion_or_deviation: false,
            has_evidence: true,
            assumption_note: None,
        };

        let res = level_quote_line(&input);
        assert_eq!(res.status, GateStatus::NeedsHumanReview);
        assert!(res.arithmetic_mismatch);
        assert_eq!(res.arithmetic_delta, Some(dec!(1500.00)));
    }

    #[test]
    fn test_missing_evidence_refuses_to_guess() {
        let input = QuoteLineInput {
            item_code: "PIP-03".to_string(),
            description: "HDPE Pipe".to_string(),
            quantity: Some(dec!(100)),
            unit: "ft".to_string(),
            target_unit: "m".to_string(),
            unit_rate: Some(dec!(120)),
            quoted_line_total: None,
            gst_rate_pct: None,
            freight_amount: None,
            has_exclusion_or_deviation: false,
            has_evidence: false,
            assumption_note: None,
        };

        let res = level_quote_line(&input);
        assert_eq!(res.status, GateStatus::MissingEvidence);
        assert!(res.landed_cost.is_none());
    }
}
