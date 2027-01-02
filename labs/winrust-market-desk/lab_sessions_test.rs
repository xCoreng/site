
// appended by the xCoreng lab to plugins/rust-search/src/script.rs
#[cfg(test)]
mod xcoreng_lab {
    use super::*;

    #[test]
    fn market_sessions_at_fixed_times() {
        let src = std::fs::read_to_string(std::env::var("XC_MOD").unwrap()).unwrap();
        let cases = [
            ("2027-01-04 09:59", "B3 off | NY off | LDN ON"),   // Monday, before B3
            ("2027-01-04 11:00", "B3 ON | NY off | LDN ON"),    // US winter: NY not open yet
            ("2027-01-04 11:30", "B3 ON | NY ON | LDN ON"),
            ("2027-01-04 13:30", "B3 ON | NY ON | LDN off"),
            ("2027-01-04 17:59", "B3 ON | NY ON | LDN off"),
            ("2027-01-04 18:00", "B3 off | NY off | LDN off"),
            ("2027-03-15 10:30", "B3 ON | NY ON | LDN ON"),     // US on summer time, UK not yet
            ("2027-04-05 04:00", "B3 off | NY off | LDN ON"),   // UK on summer time
            ("2027-11-08 10:30", "B3 ON | NY off | LDN ON"),    // back to winter
            ("2027-01-01 12:00", "B3 off | NY off | LDN off"),  // listed holiday
            ("2027-01-02 12:00", "B3 off | NY off | LDN off"),  // Saturday
            ("2027-03-29 12:00", "B3 ON | NY ON | LDN off"),    // Easter Monday: London closed
            ("2027-02-08 12:00", "B3 off | NY ON | LDN ON"),    // Carnival: B3 closed
            ("2027-01-18 12:00", "B3 ON | NY off | LDN ON"),    // New York holiday only
        ];
        let mut failed = 0;
        for (i, (now, want)) in cases.iter().enumerate() {
            let dir = std::env::temp_dir().join(format!("xc-lab-{}-{i}", std::process::id()));
            std::fs::create_dir_all(dir.join("settings")).unwrap();
            std::fs::write(dir.join("settings").join("lab.ini"), format!("test_now = {now}\n")).unwrap();
            let sc = load(&src, Arc::new(NullHost), Ctx { name: "lab".into(), dir: dir.clone() }).unwrap();
            let got = sc.call(&sc.widgets[0].2, ()).unwrap().to_string();
            println!("XC {} {now} -> {got}", if got == *want { "ok  " } else { failed += 1; "FAIL" });
            let _ = std::fs::remove_dir_all(dir);
        }
        assert_eq!(failed, 0);
    }
}
