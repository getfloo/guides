// Integer ticks: one thousandth of a dollar per minute for one second.
const USD: u64 = 60_000;

#[derive(Debug, PartialEq)]
struct Costs {
    github: u64,
    warp: u64,
    floo: u64,
}

fn monthly(green: u64, failed: u64, floo_green_s: u64) -> Costs {
    // Five minutes per green job on the reference runners. Each failure
    // lasts two whole minutes on all three. No partial-minute WarpBuild assumption.
    let reference_minutes = green * 5 + failed * 2;
    let floo_seconds = green * floo_green_s + failed * 120;
    Costs {
        github: (reference_minutes * 12 * 60).saturating_sub(18 * USD),
        warp: reference_minutes * 8 * 60,
        floo: (floo_seconds * 7).max(25 * USD),
    }
}

fn main() {
    println!("green failed floo_seconds GitHub WarpBuild Floo (USD/month)");
    for (green, failed, seconds) in [
        (500, 0, 300),
        (1000, 0, 300),
        (1000, 0, 360),
        (1000, 50, 300),
    ] {
        let costs = monthly(green, failed, seconds);
        let dollars = |ticks| ticks as f64 / USD as f64;
        println!(
            "{green} {failed} {seconds} {:.2} {:.2} {:.2}",
            dollars(costs.github),
            dollars(costs.warp),
            dollars(costs.floo)
        );
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn zero_overage_and_new_plan_floor() {
        let quiet = monthly(300, 0, 300);
        assert_eq!(quiet.github, 0);
        assert_eq!(quiet.floo, 25 * USD);
    }

    #[test]
    fn five_minute_jobs() {
        assert_eq!(
            monthly(1000, 0, 300),
            Costs {
                github: 42 * USD,
                warp: 40 * USD,
                floo: 35 * USD
            }
        );
    }

    #[test]
    fn shared_cpu_can_change_the_choice() {
        let fast = monthly(1000, 0, 342);
        let slow = monthly(1000, 0, 343);
        let tie = monthly(1000, 0, 360);
        assert!(fast.floo < fast.warp);
        assert!(slow.floo > slow.warp);
        assert_eq!(tie.floo, tie.github);
    }

    #[test]
    fn charge_failed_attempts_to_the_same_green_cohort() {
        let costs = monthly(1000, 50, 300);
        assert_eq!(costs.github, 43_200 * 60);
        assert_eq!(costs.warp, 40_800 * 60);
        assert_eq!(costs.floo, 35_700 * 60);
    }
}
